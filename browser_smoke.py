"""Exercise team workflows in two independent browser sessions."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


def login(page, username):
    page.goto("http://127.0.0.1:18937")
    page.get_by_label("Username", exact=True).fill(username)
    page.get_by_label("Password", exact=True).fill("test-only-password")
    page.get_by_role("button", name="Sign in", exact=True).click()
    page.get_by_role("heading", name="Overview").wait_for()


def create(page, section, fields):
    page.locator("nav").get_by_role("button", name=section, exact=True).click()
    page.get_by_role("button", name="Add record").click()
    for field, value in fields.items():
        control = page.locator("dialog").get_by_label(field, exact=True)
        if control.evaluate("e=>e.tagName") == "SELECT":
            control.select_option(label=value)
        else:
            control.fill(value)
    page.get_by_role("button", name="Save", exact=True).click()
    page.locator("dialog").wait_for(state="hidden")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        os.environ["FACET_DB"] = str(Path(directory) / "test.sqlite3")
        from server import add_staff, open_db
        db = open_db()
        add_staff(db, "manager", "test-only-password", True)
        db.close()
        proc = subprocess.Popen([sys.executable, "server.py", "--port", "18937"])
        try:
            for attempt in range(80):
                try:
                    urlopen("http://127.0.0.1:18937", timeout=1).close()
                    break
                except OSError:
                    time.sleep(.1)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
                manager, employee = browser.new_page(), browser.new_page()
                login(manager, "manager")
                manager.get_by_text("Add team member", exact=True).click()
                manager.locator("dialog [name=username]").fill("employee")
                manager.locator("dialog [name=password]").fill("test-only-password")
                manager.get_by_role("button", name="Save", exact=True).click()
                manager.locator("dialog").wait_for(state="hidden")
                login(employee, "employee")
                assert not employee.get_by_text("Add team member").count()
                create(manager, "Contacts", {"Name":"Example Buyer"})
                create(employee, "Inventory", {"Name":"Oval diamond","SKU":"T-01","Carats":"1.82"})
                create(manager, "Deals", {"Name":"Oval quote","Contact":"Example Buyer · #1",
                       "Item":"Oval diamond · T-01","Stage":"Reserved","Amount":"650"})
                employee.get_by_role("button", name="Refresh").click()
                employee.get_by_role("cell", name="Reserved").wait_for()
                create(employee, "Follow-ups", {"Name":"Send grading report","Contact":"Example Buyer · #1","Due":"2026-12-01"})
                manager.locator("nav").get_by_text("Overview").click()
                manager.get_by_text("Send grading report").wait_for()
                manager.get_by_role("button", name="Sign out").click()
                manager.get_by_role("heading", name="Workspace sign in").wait_for()
                assert manager.request.get("http://127.0.0.1:18937/api/state").status == 401
                browser.close()
                print("Two-user browser workflow passed.")
        finally:
            proc.terminate()
            proc.wait()
