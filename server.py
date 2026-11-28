"""Facet Desk shared workspace. Use the CLI to provision its administrator."""
import argparse
from contextlib import closing
from getpass import getpass
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import sqlite3
import time

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles

from crm import DEFAULT_DB, FIELDS, OPTIONS, REQUIRED, connect, save

ROOT = Path(__file__).resolve().parent
DATABASE = Path(os.getenv("FACET_DB", DEFAULT_DB))
SECURE = os.getenv("FACET_HTTPS") == "1"


def open_db():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    db = connect(DATABASE)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS staff (
            id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE,
            salt BLOB NOT NULL, digest BLOB NOT NULL, admin INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY, staff_id INTEGER REFERENCES staff(id), expiry INTEGER);
        CREATE TABLE IF NOT EXISTS attempts (name TEXT PRIMARY KEY, count INTEGER, since INTEGER);
    """)
    return db


def digest(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64*1024*1024)


def add_staff(db, username, password, admin=False):
    username = username.strip()
    if not username or len(username) > 80 or not 12 <= len(password) <= 256:
        raise ValueError("Enter a username and a password of 12–256 characters.")
    salt = secrets.token_bytes(16)
    db.execute("INSERT INTO staff(username,salt,digest,admin) VALUES (?,?,?,?)",
               (username, salt, digest(password, salt), int(admin)))
    db.commit()


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def reply(message, status):
    return JSONResponse({"error": message}, status_code=status)


def handle(request, data):
    action = request.path_params["action"]
    now = int(time.time())
    with closing(open_db()) as db:
        if action == "login" and request.method == "POST":
            username = data.get("username", "").strip().lower()
            password = data.get("password", "")
            if len(password) > 256 or len(username) > 80:
                return reply("Invalid credentials.", 401)
            with db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("DELETE FROM attempts WHERE since<=?", (now-300,))
                db.execute("INSERT INTO attempts VALUES (?,1,?) ON CONFLICT(name) DO UPDATE SET count=count+1", (username, now))
                count = db.execute("SELECT count FROM attempts WHERE name=?", (username,)).fetchone()[0]
            if count > 12:
                return reply("Too many attempts. Try again in five minutes.", 429)
            user = db.execute("SELECT * FROM staff WHERE username=?", (username,)).fetchone()
            candidate = digest(password, user["salt"] if user else bytes(16))
            if not user or not hmac.compare_digest(candidate, user["digest"]):
                return reply("Invalid username or password.", 401)
            token = secrets.token_urlsafe(32)
            with db:
                db.execute("DELETE FROM attempts WHERE name=?", (username,))
                db.execute("DELETE FROM sessions WHERE expiry<=?", (now,))
                db.execute("INSERT INTO sessions VALUES (?,?,?)", (token_hash(token), user["id"], now+43200))
            response = JSONResponse({"ok": True})
            response.set_cookie("facet", token, max_age=43200, httponly=True, secure=SECURE, samesite="strict")
            return response
        key = token_hash(request.cookies.get("facet", ""))
        user = db.execute("""SELECT username,admin FROM staff JOIN sessions ON staff.id=sessions.staff_id
                             WHERE token=? AND expiry>?""", (key, now)).fetchone()
        if not user:
            return reply("Sign in to continue.", 401)
        if action == "state" and request.method == "GET":
            db.execute("BEGIN")
            rows = {table: [dict(row) for row in db.execute(f"SELECT * FROM {table} ORDER BY id DESC")] for table in FIELDS}
            return JSONResponse(dict(user=dict(user), records=rows, fields=FIELDS, options=OPTIONS, required=sorted(REQUIRED)))
        if request.method != "POST":
            return reply("Unknown action.", 404)
        if action == "logout":
            with db:
                db.execute("DELETE FROM sessions WHERE token=?", (key,))
            response = JSONResponse({"ok": True})
            response.delete_cookie("facet")
            return response
        if action == "staff":
            if not user["admin"]:
                return reply("Administrator access required.", 403)
            add_staff(db, data["username"], data["password"])
        elif action in ("save", "delete"):
            table = data["table"]
            if table not in FIELDS:
                return reply("Unknown register.", 400)
            db.execute("BEGIN IMMEDIATE")
            pk = data.get("id")
            if pk is not None:
                row = db.execute(f"SELECT * FROM {table} WHERE id=?", (pk,)).fetchone()
                if not row or dict(row) != data.get("original"):
                    return reply("Another user changed this record. Reload the workspace before editing.", 409)
            if action == "save":
                save(db, table, pk, data["values"])
            elif pk is not None:
                with db:
                    db.execute(f"DELETE FROM {table} WHERE id=?", (pk,))
        else:
            return reply("Unknown action.", 404)
        return JSONResponse({"ok": True})


async def api(request):
    data = {}
    if request.method == "POST":
        if request.headers.get("content-type","").split(";")[0] != "application/json" or request.headers.get("x-facet-request") != "1":
            return reply("Invalid request.", 400)
        try:
            data = await request.json()
        except ValueError:
            return reply("Invalid JSON.", 400)
    try:
        response = await run_in_threadpool(handle, request, data)
    except sqlite3.IntegrityError:
        response = reply("Duplicate username or SKU, allocated item, or record still in use.", 409)
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
        response = reply("Check the required fields, linked records, dates and numeric values.", 400)
    response.headers["Cache-Control"] = "no-store"
    return response


async def index(request):
    return FileResponse(ROOT / "static/index.html")


app = Starlette(routes=[Route("/", index), Route("/api/{action}", api, methods=["GET","POST"]),
                       Mount("/static", StaticFiles(directory=ROOT / "static"))])

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--create-admin", metavar="USERNAME")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.create_admin:
        with closing(open_db()) as db:
            add_staff(db, args.create_admin, getpass("New admin password (12+ characters): "), True)
    else:
        import uvicorn
        uvicorn.run(app, host=args.host, port=args.port)
