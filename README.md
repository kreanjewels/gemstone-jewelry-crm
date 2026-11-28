# Facet Desk
A single-user desktop CRM for gemstone dealers and jewelry retailers. Runs offline with Python 3.10+, Tk and SQLite. Each inventory record represents one individually tracked stone or finished piece.

## Run
Download or clone the source, open its folder and run:

    python crm.py

On Windows use `py crm.py` if needed. On Linux install your distribution's Tkinter package (e.g. python3-tk). A graphical desktop is required.

## Workflow
1. Add a retail client, trade buyer, prospect or supplier in Contacts.
2. Register a piece in Inventory with its unique SKU, carat weight, origin, shape, color, clarity, metal and grading report.
3. Create a deal linked to the customer and optionally a piece. Record the quoted amount and currency. Move it from Inquiry to Quoted, Reserved, Won or Lost. Reserved blocks competing allocations and Won marks the piece sold. Reopening or deleting the allocating deal releases the piece.
4. Schedule a dated follow-up for a contact. Open the Overview to see due and overdue work. Edit the task to mark it Done.
5. Search any register by its displayed fields. Double-click a record to edit. Linked contacts and pieces are protected from deletion.

## Data and backup
The application starts empty. Records persist under your home directory in `.facet-desk/workspace.sqlite3`. Use **Back up workspace** to save a SQLite snapshot. To open a backup or another workspace, run `python crm.py --database path/to/backup.sqlite3`. Opening a backup this way edits that copy. Keep business databases in a private directory outside the public repository. Access follows operating-system file permissions.

## Checks
Run `python -m unittest -v` for the database workflow tests.
