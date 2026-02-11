import tempfile
from pathlib import Path

from inventory_system import InventoryManager, Product


def test_add_and_list_products():
    with tempfile.TemporaryDirectory() as tmp:
        manager = InventoryManager(Path(tmp) / "db.sqlite3")
        manager.add_product(
            Product(
                sku="sku-100",
                name="Keyboard",
                category="Peripherals",
                unit_price=45.5,
                quantity=12,
                reorder_level=3,
            )
        )

        products = manager.list_products()
        assert len(products) == 1
        assert products[0]["sku"] == "SKU-100"
        assert products[0]["name"] == "Keyboard"


def test_move_stock_and_negative_prevention():
    with tempfile.TemporaryDirectory() as tmp:
        manager = InventoryManager(Path(tmp) / "db.sqlite3")
        manager.add_product(
            Product(
                sku="S-200",
                name="Monitor",
                category="Displays",
                unit_price=200,
                quantity=5,
                reorder_level=2,
            )
        )

        manager.move_stock("S-200", "OUT", 3, "sale")
        assert manager.list_products()[0]["quantity"] == 2

        try:
            manager.move_stock("S-200", "OUT", 10)
            assert False, "Expected ValueError for insufficient stock"
        except ValueError as exc:
            assert "Insufficient stock" in str(exc)


def test_metrics_low_stock_count():
    with tempfile.TemporaryDirectory() as tmp:
        manager = InventoryManager(Path(tmp) / "db.sqlite3")
        manager.add_product(Product("A1", "Cable", "Accessories", 5, 2, 2))
        manager.add_product(Product("A2", "Dock", "Accessories", 80, 10, 3))

        metrics = manager.metrics()

        assert metrics["total_skus"] == 2
        assert metrics["total_units"] == 12
        assert metrics["low_stock_items"] == 1
