# Facet Desk · Gemstone & Jewelry CRM
A browser-based CRM for a jewelry sales team. Each employee signs in with their own account. Staff share one server-side SQLite database of clients, suppliers, gemstones, finished jewelry, deals and follow-ups. Business records stay on the server you operate.

## Start the web app
Use Python 3.10 or newer. In the project directory:

    python -m venv .venv

Activate the environment with `.venv\Scripts\activate` on Windows or `source .venv/bin/activate` on macOS/Linux. Then:

    python -m pip install -r requirements.txt
    python server.py --create-admin manager
    python server.py

Open http://127.0.0.1:8000 in a browser. Sign in as manager using the password you chose. On Overview select **Add team member** to create individual employee logins. Staff can manage all business records. Only administrators can provision accounts.

## Run for your team
Run one persistent application instance on your server. Set FACET_DB to an absolute path on a persistent volume for both account provisioning and normal startup. The default is ~/.facet-desk/workspace.sqlite3 and existing Facet Desk records remain compatible. For a shared installation put an HTTPS reverse proxy in front of the application, set FACET_HTTPS=1 on the application process and forward traffic to its loopback port. Staff open the proxy's HTTPS address on their computers or phones. The CLI accepts --host and --port for other network configurations. Public GitHub hosts the source; the running service needs a Python server and persistent disk.

## Sales workflow
- Add contacts and suppliers. Record a unique SKU for each individual stone or piece, including dimensions of quality such as carats, origin, shape, clarity, metal and grading report.
- Create a deal with a contact, optional item, currency and quote. Reserved allocates the piece. Won marks it sold. Competing allocations are rejected. Changing the deal to Lost releases its allocation.
- Schedule a dated follow-up, then mark it Done after contacting the client. The overview lists the earliest open tasks first.
- Click a record name to edit or delete. Updates from another staff member are checked before saving. Refresh a register to see the latest changes.
- Back up the SQLite file with SQLite's online backup command or stop the server before copying it. Keep backups and the live database outside the repository.

## Verify
Run `python -m unittest -v` for database workflow tests. The optional browser smoke test exercises real Chromium sessions for an administrator and employee against a temporary database. Install Playwright with `python -m pip install playwright`, install Chromium with `python -m playwright install chromium`, then run `python browser_smoke.py`. Set CHROMIUM_PATH to use a system Chromium binary.
