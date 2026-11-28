import sqlite3
import tempfile
import unittest
from pathlib import Path
from crm import connect, save


class Workflow(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.sqlite3"
        self.db = connect(self.path)
        self.addCleanup(self.db.close)
        self.contact = save(self.db, "Contacts", None, dict(Name="Example", Relationship="Trade buyer"))
        self.piece = dict(Name="Oval diamond", SKU="EX-1", Category="Loose diamond", Origin="Natural", Carats="1.04")
        self.item = save(self.db, "Inventory", None, self.piece)
        self.deal = dict(Name="Oval inquiry", Contact=self.contact, Item=self.item, Stage="Quoted", Currency="USD", Amount="1200.50")

    def test_allocation(self):
        first = save(self.db, "Deals", None, self.deal)
        second = save(self.db, "Deals", None, self.deal)
        save(self.db, "Deals", first, dict(self.deal, Stage="Reserved"))
        with self.assertRaises(sqlite3.IntegrityError):
            save(self.db, "Deals", second, dict(self.deal, Stage="Won"))
        save(self.db, "Deals", first, dict(self.deal, Stage="Lost"))
        save(self.db, "Deals", second, dict(self.deal, Stage="Won"))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("DELETE FROM Contacts WHERE id=?", (self.contact,))

    def test_followup_persistence(self):
        fields = dict(Name="Send report", Contact=self.contact, Due="2026-12-01", Status="Open")
        task = save(self.db, "Followups", None, fields)
        save(self.db, "Followups", task, dict(fields, Status="Done"))
        other = connect(self.path)
        self.addCleanup(other.close)
        self.assertEqual(other.execute("SELECT Status FROM Followups").fetchone()[0], "Done")

    def test_validation(self):
        with self.assertRaises(sqlite3.IntegrityError):
            save(self.db, "Inventory", None, dict(self.piece, SKU="ex-1"))
        with self.assertRaises(ValueError):
            save(self.db, "Deals", None, dict(self.deal, Amount="-1"))
