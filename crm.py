"""Facet Desk • local gemstone and jewelry CRM."""
import argparse
import sqlite3
import tkinter as tk
from contextlib import closing
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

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


class Desk:
    def __init__(self, root, db):
        self.root, self.db = root, db
        root.title("Facet Desk | Gemstone & Jewelry CRM")
        root.geometry("1130x710")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", rowheight=32)
        style.configure("Treeview.Heading", background="#e6eee8", padding=5)
        top = tk.Frame(root, bg="#173e36", padx=22, pady=18)
        top.pack(fill="x")
        tk.Label(top, text="Facet Desk", font=("Georgia", 25), fg="white", bg="#173e36").pack(side="left")
        tk.Label(top, text="Gemstone & Jewelry CRM", fg="#dee9de", bg="#173e36", padx=20).pack(side="left")
        ttk.Button(top, text="Back up workspace", command=self.backup).pack(side="right")
        nav = ttk.Frame(root, padding=12)
        nav.pack(fill="x")
        for section in ["Overview", *FIELDS]:
            ttk.Button(nav, text=LABEL.get(section, section), command=lambda s=section: self.show(s)).pack(side="left", padx=3)
        self.body = ttk.Frame(root, padding=18)
        self.body.pack(expand=True, fill="both")
        self.show("Overview")

    def backup(self):
        path = filedialog.asksaveasfilename(defaultextension=".sqlite3", initialfile="facet-backup.sqlite3")
        if path:
            try:
                live = self.db.execute("PRAGMA database_list").fetchone()[2]
                if Path(path).resolve() == Path(live).resolve():
                    raise ValueError("Choose a different file from the active workspace.")
                with closing(sqlite3.connect(path)) as target:
                    self.db.backup(target)
                messagebox.showinfo("Backup", "Workspace backup saved.")
            except (OSError, sqlite3.Error, ValueError) as err:
                messagebox.showerror("Backup", str(err))

    def show(self, section):
        self.section = section
        for widget in self.body.winfo_children():
            widget.destroy()
        ttk.Label(self.body, text=LABEL.get(section, section), font=("Georgia", 23)).pack(anchor="w", pady=(0, 12))
        if section == "Overview":
            for table in FIELDS:
                count = self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                ttk.Button(self.body, text=f"{LABEL.get(table, table)}   ·   {count}", command=lambda s=table: self.show(s)).pack(fill="x", pady=3)
            ttk.Label(self.body, text="Due and overdue", font=("Georgia", 16)).pack(anchor="w", pady=(20, 6))
            rows = self.db.execute("""SELECT Due, f.Name, c.Name FROM Followups f JOIN Contacts c ON c.id=f.Contact
                                      WHERE Status='Open' AND Due<=? ORDER BY Due, f.id LIMIT 8""", (date.today().isoformat(),)).fetchall()
            for row in rows:
                ttk.Label(self.body, text="   ·   ".join(row)).pack(anchor="w")
            if not rows:
                ttk.Label(self.body, text="No follow-ups due today or earlier.").pack(anchor="w")
            return
        bar = ttk.Frame(self.body)
        bar.pack(fill="x", pady=6)
        ttk.Label(bar, text="Search").pack(side="left")
        self.query = tk.StringVar()
        ttk.Entry(bar, textvariable=self.query).pack(side="left", padx=8)
        for title, action in [("Add", lambda: self.editor()), ("Edit", lambda: self.selected(self.editor)), ("Delete", lambda: self.selected(self.delete))]:
            ttk.Button(bar, text=title, command=action).pack(side="left", padx=2)
        cols = list(FIELDS[section])
        if section == "Inventory":
            cols.insert(2, "Availability")
        panel = ttk.Frame(self.body)
        panel.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(panel, columns=cols, show="headings", selectmode="browse")
        self.tree.grid(row=0, column=0, sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(0, weight=1)
        for axis, orient, pos, sticky in [("x", "horizontal", (1, 0), "ew"), ("y", "vertical", (0, 1), "ns")]:
            scroll = ttk.Scrollbar(panel, orient=orient, command=getattr(self.tree, axis+"view"))
            scroll.grid(row=pos[0], column=pos[1], sticky=sticky)
            self.tree.configure(**{axis+"scrollcommand": scroll.set})
        for col in cols:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=170 if col in ["Name", "Notes"] else 120)
        self.tree.bind("<Double-1>", lambda e: self.selected(self.editor))
        self.query.trace_add("write", lambda *_: self.refresh())
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        section = self.section
        lookups = {k: dict(self.db.execute(f"SELECT id,Name FROM {v}")) for k, v in LINKS.items()}
        stock = dict(self.db.execute("SELECT Item,Stage FROM Deals WHERE Stage IN ('Won','Reserved')"))
        for key, *values in self.db.execute(f"SELECT * FROM {section} ORDER BY id DESC"):
            row = [lookups[f].get(v, "") if f in LINKS else v or "" for f, v in zip(FIELDS[section], values)]
            if section == "Inventory":
                row.insert(2, {"Won": "Sold", "Reserved": "Reserved"}.get(stock.get(key), "Available"))
            if self.query.get().casefold() in " ".join(row).casefold():
                self.tree.insert("", "end", iid=str(key), values=row)

    def selected(self, action):
        selection = self.tree.selection()
        if selection:
            action(int(selection[0]))
        else:
            messagebox.showinfo("Select a record", "Select a row first.")

    def delete(self, key):
        if messagebox.askyesno("Delete record", "Permanently delete the selected record?"):
            try:
                with self.db:
                    self.db.execute(f"DELETE FROM {self.section} WHERE id=?", (key,))
                self.refresh()
            except sqlite3.IntegrityError:
                messagebox.showerror("Record in use", "Remove or reassign linked records first.")

    def editor(self, key=None):
        table = self.section
        fields = FIELDS[table]
        values = self.db.execute(f"SELECT * FROM {table} WHERE id=?", (key,)).fetchone()[1:] if key else [""]*len(fields)
        win = tk.Toplevel(self.root)
        win.title(("Edit" if key else "Add") + " record")
        win.transient(self.root)
        win.grab_set()
        form = ttk.Frame(win, padding=14)
        form.pack(fill="both", expand=True)
        variables, choices = {}, {}
        for i, (field, value) in enumerate(zip(fields, values)):
            ttk.Label(form, text=field + (" *" if field in REQUIRED else "")).grid(row=i, column=0, sticky="w", padx=5, pady=3)
            opts = OPTIONS.get(field)
            if field in LINKS:
                choices[field] = {f"{name} (#{pk})": pk for pk, name in self.db.execute(f"SELECT id,Name FROM {LINKS[field]} ORDER BY Name")}
                opts = ([""] if field not in REQUIRED else []) + list(choices[field])
                value = next((k for k,v in choices[field].items() if v == value), "")
            var = tk.StringVar(value=value or (opts[0] if opts else date.today().isoformat() if field=="Due" else ""))
            variables[field] = var
            widget = ttk.Combobox(form, textvariable=var, values=opts, state="readonly", width=38) if opts is not None else ttk.Entry(form, textvariable=var, width=40)
            widget.grid(row=i, column=1, sticky="ew", pady=3)
        def submit():
            data = {k: var.get() for k,var in variables.items()}
            for field, options in choices.items():
                data[field] = options.get(data[field], "")
            try:
                save(self.db, table, key, data)
            except sqlite3.IntegrityError:
                messagebox.showerror("Unable to save", "Check for a duplicate SKU, an already allocated item, or a missing linked record.", parent=win)
                return
            except ValueError as err:
                messagebox.showerror("Check record", str(err), parent=win)
                return
            win.destroy()
            self.refresh()
        ttk.Button(form, text="Save record", command=submit).grid(row=len(fields), column=1, sticky="e", pady=8)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    args.database.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(args.database)) as database:
        window = tk.Tk()
        Desk(window, database)
        window.mainloop()
