# Inventory Management System

A Python-based inventory management system that runs as a command-line application and persists data in SQLite.

## Features
- Add products with SKU, name, category, price, quantity, and reorder level.
- List all products in a tabular output.
- Record stock movements:
  - `IN` for replenishment
  - `OUT` for sales/consumption
- Prevent outbound movements that would result in negative stock.
- View inventory metrics and recent stock movement history.
- Delete products by SKU.

## Requirements
- Python 3.10+
- `pytest` for running tests

## Setup
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

### Add a product
```bash
python inventory_system.py add --sku SKU-101 --name "Laptop" --category "Electronics" --price 1099.99 --quantity 15 --reorder 5
```

### List products
```bash
python inventory_system.py list
```

### Move stock in/out
```bash
python inventory_system.py move --sku SKU-101 --type OUT --quantity 2 --note "Order #SO-9921"
python inventory_system.py move --sku SKU-101 --type IN --quantity 10 --note "Restock"
```

### Report metrics and movement history
```bash
python inventory_system.py report
```

### Delete a product
```bash
python inventory_system.py delete --sku SKU-101
```

## Testing
```bash
pytest
```

## File Structure
- `inventory_system.py` — core inventory logic and CLI commands.
- `tests/test_inventory_system.py` — automated tests for business rules.
- `inventory.db` — SQLite database file created at runtime.
