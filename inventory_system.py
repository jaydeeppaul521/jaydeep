from __future__ import annotations

import argparse
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

DB_PATH = Path(__file__).resolve().parent / "inventory.db"


@dataclass
class Product:
    sku: str
    name: str
    category: str
    unit_price: float
    quantity: int
    reorder_level: int


class InventoryManager:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with closing(self._connect()) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sku TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    unit_price REAL NOT NULL CHECK(unit_price >= 0),
                    quantity INTEGER NOT NULL CHECK(quantity >= 0),
                    reorder_level INTEGER NOT NULL CHECK(reorder_level >= 0),
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS stock_movements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    movement_type TEXT NOT NULL CHECK(movement_type IN ('IN', 'OUT')),
                    quantity INTEGER NOT NULL CHECK(quantity > 0),
                    note TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
                );
                """
            )
            conn.commit()

    def add_product(self, product: Product) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                """
                INSERT INTO products (sku, name, category, unit_price, quantity, reorder_level, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    product.sku.upper(),
                    product.name,
                    product.category,
                    product.unit_price,
                    product.quantity,
                    product.reorder_level,
                    datetime.utcnow().isoformat(timespec="seconds"),
                ),
            )
            conn.commit()

    def list_products(self) -> list[sqlite3.Row]:
        with closing(self._connect()) as conn:
            return conn.execute(
                "SELECT * FROM products ORDER BY name COLLATE NOCASE"
            ).fetchall()

    def delete_product(self, sku: str) -> bool:
        with closing(self._connect()) as conn:
            cur = conn.execute("DELETE FROM products WHERE sku = ?", (sku.upper(),))
            conn.commit()
            return cur.rowcount > 0

    def move_stock(self, sku: str, movement_type: str, quantity: int, note: str = "") -> None:
        if quantity <= 0:
            raise ValueError("Quantity must be positive")
        movement_type = movement_type.upper()
        if movement_type not in {"IN", "OUT"}:
            raise ValueError("Movement type must be IN or OUT")

        with closing(self._connect()) as conn:
            product = conn.execute(
                "SELECT id, quantity FROM products WHERE sku = ?", (sku.upper(),)
            ).fetchone()

            if product is None:
                raise ValueError(f"Product with SKU {sku} not found")

            current_qty = int(product["quantity"])
            new_qty = current_qty + quantity if movement_type == "IN" else current_qty - quantity
            if new_qty < 0:
                raise ValueError("Insufficient stock for outbound movement")

            conn.execute(
                "UPDATE products SET quantity = ? WHERE id = ?",
                (new_qty, int(product["id"])),
            )
            conn.execute(
                """
                INSERT INTO stock_movements (product_id, movement_type, quantity, note, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    int(product["id"]),
                    movement_type,
                    quantity,
                    note or None,
                    datetime.utcnow().isoformat(timespec="seconds"),
                ),
            )
            conn.commit()

    def movement_history(self, limit: int = 10) -> list[sqlite3.Row]:
        with closing(self._connect()) as conn:
            return conn.execute(
                """
                SELECT sm.*, p.sku, p.name
                FROM stock_movements sm
                JOIN products p ON p.id = sm.product_id
                ORDER BY sm.created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

    def metrics(self) -> dict[str, int]:
        products = self.list_products()
        return {
            "total_skus": len(products),
            "total_units": sum(int(row["quantity"]) for row in products),
            "low_stock_items": sum(
                1 for row in products if int(row["quantity"]) <= int(row["reorder_level"])
            ),
        }


def _render_table(rows: Iterable[sqlite3.Row]) -> str:
    rows = list(rows)
    if not rows:
        return "No records found."

    headers = ["sku", "name", "category", "unit_price", "quantity", "reorder_level"]
    widths = {
        h: max(len(h), *(len(str(row[h])) for row in rows))
        for h in headers
    }

    def fmt(row: sqlite3.Row) -> str:
        return " | ".join(str(row[h]).ljust(widths[h]) for h in headers)

    top = " | ".join(h.ljust(widths[h]) for h in headers)
    sep = "-+-".join("-" * widths[h] for h in headers)
    body = "\n".join(fmt(row) for row in rows)
    return f"{top}\n{sep}\n{body}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Inventory Management System (CLI)")
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="Add a product")
    add.add_argument("--sku", required=True)
    add.add_argument("--name", required=True)
    add.add_argument("--category", default="General")
    add.add_argument("--price", type=float, required=True)
    add.add_argument("--quantity", type=int, required=True)
    add.add_argument("--reorder", type=int, default=0)

    sub.add_parser("list", help="List products")

    move = sub.add_parser("move", help="Move stock in or out")
    move.add_argument("--sku", required=True)
    move.add_argument("--type", choices=["IN", "OUT", "in", "out"], required=True)
    move.add_argument("--quantity", type=int, required=True)
    move.add_argument("--note", default="")

    delete = sub.add_parser("delete", help="Delete product")
    delete.add_argument("--sku", required=True)

    sub.add_parser("report", help="Show metrics and movement history")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    manager = InventoryManager()

    try:
        if args.command == "add":
            manager.add_product(
                Product(
                    sku=args.sku,
                    name=args.name,
                    category=args.category,
                    unit_price=args.price,
                    quantity=args.quantity,
                    reorder_level=args.reorder,
                )
            )
            print(f"Added {args.name} ({args.sku.upper()})")

        elif args.command == "list":
            print(_render_table(manager.list_products()))

        elif args.command == "move":
            manager.move_stock(args.sku, args.type, args.quantity, args.note)
            print(f"Recorded {args.type.upper()} movement for {args.sku.upper()}")

        elif args.command == "delete":
            deleted = manager.delete_product(args.sku)
            print("Product deleted" if deleted else "Product not found")

        elif args.command == "report":
            metrics = manager.metrics()
            print("Inventory Metrics")
            print("-----------------")
            print(f"Total SKUs: {metrics['total_skus']}")
            print(f"Total Units: {metrics['total_units']}")
            print(f"Low Stock Items: {metrics['low_stock_items']}")
            print("\nRecent Movements")
            print("----------------")
            history = manager.movement_history()
            if not history:
                print("No movement history available.")
            else:
                for row in history:
                    note = f" | note={row['note']}" if row["note"] else ""
                    print(
                        f"{row['created_at']} | {row['movement_type']} | {row['sku']} | qty={row['quantity']}{note}"
                    )

    except sqlite3.IntegrityError as exc:
        print(f"Database error: {exc}")
        return 1
    except ValueError as exc:
        print(f"Validation error: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
