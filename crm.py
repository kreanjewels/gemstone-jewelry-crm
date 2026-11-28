"""Facet Desk • local gemstone and jewelry CRM."""
import sqlite3
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

# Columns are shared by the editor, register, and search.
FIELDS = {
    "Contacts": ["Name", "Relationship", "Company", "Email", "Phone", "Location", "Notes"],
    "Inventory": ["Name", "SKU", "Category", "Origin", "Shape", "Carats", "Color", "Clarity", "Metal", "Lab and report", "Notes"],
    "Deals": ["Name", "Contact", "Item", "Stage", "Currency", "Amount", "Notes"],
    "Followups": ["Name", "Contact", "Due", "Status", "Notes"],
}
OPTIONS = {
    "Relationship": ["Retail client", "Trade buyer", "Supplier", "Prospect"],
    "Category": ["Loose diamond", "Colored gemstone", "Ring", "Band", "Earrings", "Pendant", "Bracelet", "Necklace", "Other"],
    "Origin": ["Unspecified", "Natural", "Lab-grown", "Mixed"],
    "Stage": ["Inquiry", "Quoted", "Reserved", "Won", "Lost"],
    "Currency": ["USD", "INR", "EUR", "GBP", "CAD", "AUD", "AED"],
    "Status": ["Open", "Done"],
}
LINKS = {"Contact": "Contacts", "Item": "Inventory"}
REQUIRED = {"Name", "SKU", "Due", "Amount", "Contact", *OPTIONS}
LABEL = {"Followups": "Follow-ups"}
DEFAULT_DB = Path.home() / ".facet-desk" / "workspace.sqlite3"


def connect(path):
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    for table, fields in FIELDS.items():
        columns = []
        for field in fields:
            kind = "INTEGER REFERENCES " + LINKS[field] + "(id)" if field in LINKS else "TEXT"
            columns.append(f'"{field}" {kind}' + (" NOT NULL" if field in REQUIRED else ""))
        db.execute(f'CREATE TABLE IF NOT EXISTS {table} (id INTEGER PRIMARY KEY, {", ".join(columns)})')
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS sku ON Inventory(SKU COLLATE NOCASE)")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS allocated ON Deals(Item)
                  WHERE Stage IN ('Reserved','Won') AND Item IS NOT NULL""")
    return db


def save(db, table, record_id, values):
    columns = FIELDS[table]
    record = {field: str(values.get(field, "")).strip() for field in columns}
    for field, value in record.items():
        if field in REQUIRED and not value:
            raise ValueError(f"Enter a value for {field}.")
        if field in OPTIONS and value not in OPTIONS[field]:
            raise ValueError(f"Choose a valid {field}.")
        if field in LINKS:
            record[field] = int(value) if value else None
        if field in ("Carats", "Amount") and value:
            try:
                number = Decimal(value)
                if not number.is_finite() or number < 0 or number > Decimal("999999999999") or number.as_tuple().exponent < (-2 if field == "Amount" else -4):
                    raise InvalidOperation
            except InvalidOperation:
                raise ValueError(f"Check {field} and its decimal precision.") from None
            record[field] = format(number, "f")
        if field == "Due":
            try:
                record[field] = date.fromisoformat(value).isoformat()
            except ValueError:
                raise ValueError("Enter the due date as YYYY-MM-DD.") from None
    with db:
        if record_id is None:
            names = ", ".join(f'"{f}"' for f in columns)
            return db.execute(f'INSERT INTO {table} ({names}) VALUES ({",".join("?" for _ in columns)})', list(record.values())).lastrowid
        setters = ", ".join(f'"{f}"=?' for f in columns)
        db.execute(f"UPDATE {table} SET {setters} WHERE id=?", [*record.values(), record_id])
        return record_id
