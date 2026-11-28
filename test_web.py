import json
import os
from contextlib import closing
import subprocess
import sys
import tempfile
import time
import unittest
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPCookieProcessor, Request

import server


class SharedWorkspace(unittest.TestCase):
    def test_shared_sales_workflow(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        db_path = Path(directory.name) / "workspace.sqlite3"
        previous = server.DATABASE
        server.DATABASE = db_path
        self.addCleanup(setattr, server, "DATABASE", previous)
        with closing(server.open_db()) as db:
            server.add_staff(db, "admin", "example-test-password", True)
        proc = subprocess.Popen([sys.executable, "server.py", "--port", "18938"],
                                env={**os.environ, "FACET_DB": str(db_path)}, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        self.addCleanup(proc.wait)
        self.addCleanup(proc.terminate)
        admin, staff = [build_opener(HTTPCookieProcessor(CookieJar())) for _ in range(2)]
        url = "http://127.0.0.1:18938"
        for attempt in range(60):
            try:
                with admin.open(url, timeout=1) as response:
                    self.assertIn(b"Workspace sign in", response.read())
                break
            except OSError:
                time.sleep(.1)

        def api(client, action, payload=None, expected=200):
            req = Request(url+"/api/"+action, data=None if payload is None else json.dumps(payload).encode(),
                          headers={"Content-Type":"application/json", "X-Facet-Request":"1"})
            try:
                response = client.open(req)
            except HTTPError as err:
                response = err
            with response:
                self.assertEqual(response.status, expected)
                return json.load(response)

        api(staff, "state", expected=401)
        api(admin, "login", dict(username="admin", password="example-test-password"))
        login = dict(username="seller", password="another-test-password")
        api(admin, "staff", login)
        api(staff, "login", login)
        api(staff, "staff", login, 403)
        api(admin, "save", dict(table="Contacts", values=dict(Name="Buyer", Relationship="Trade buyer")))
        api(staff, "save", dict(table="Inventory", values=dict(Name="Oval", SKU="T-1", Category="Loose diamond", Origin="Natural")))
        api(admin, "save", dict(table="Deals", values=dict(Name="Quote", Contact=1, Item=1, Amount="899", Stage="Reserved", Currency="USD")))
        api(staff, "save", dict(table="Followups", values=dict(Name="Send report", Contact=1, Due="2026-12-01", Status="Open")))
        records = api(staff, "state")["records"]
        self.assertEqual(records["Deals"][0]["Item"], records["Inventory"][0]["id"])
        row = records["Followups"][0]
        update = dict(table="Followups", id=row["id"], original=row, values={**row,"Status":"Done"})
        api(staff, "save", update)
        api(admin, "save", update, 409)
        updated = api(admin,"state")["records"]["Followups"][0]
        self.assertEqual(updated["Status"],"Done")
        api(admin,"delete",dict(table="Followups",id=row["id"],original=updated))
        api(staff,"logout",{})
        api(staff,"state",expected=401)
