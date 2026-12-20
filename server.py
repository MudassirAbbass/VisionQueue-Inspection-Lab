"""Single-process WSGI service. Run behind a TLS reverse proxy for remote use."""
import hashlib
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import threading
import time
from contextlib import closing
from pathlib import Path

from flask import Flask, abort, g, jsonify, request, send_file
from werkzeug.exceptions import HTTPException

import app as engine
import study

ROOT = Path(__file__).resolve().parent
STORE = Path(os.getenv("DATA_DIR", ROOT / "outputs" / "service")).resolve()
INDEX = "catalog.sqlite3"
LOCK = threading.RLock()
web = Flask(__name__, static_folder=None)
web.config.update(MAX_CONTENT_LENGTH=16 * 1024 * 1024, TRUSTED_HOSTS=None)
COOKIE = "lab_" + str(engine.PROJECT)
TOKEN = os.getenv("WORKSPACE_KEY", "")
PRIVATE = bool(TOKEN)
SECURE = os.getenv("SECURE_COOKIES", "0") == "1"
TTL = 7 * 86400
RATE = {}
BOOT = time.monotonic()


def db():
    STORE.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(STORE / INDEX, timeout=5)
    con.execute("CREATE TABLE IF NOT EXISTS runs(owner TEXT, id TEXT, kind TEXT, ts INTEGER, PRIMARY KEY(owner,id))")
    con.execute("CREATE INDEX IF NOT EXISTS recent ON runs(ts)")
    return con


def clean(con):
    old = con.execute("SELECT owner,id FROM runs WHERE ts < ?", (time.time()-TTL,)).fetchall()
    for owner, key in old:
        shutil.rmtree(STORE / owner / key, ignore_errors=True)
        con.execute("DELETE FROM runs WHERE owner=? AND id=?", (owner, key))


@web.before_request
def scope():
    if request.path == "/healthz":
        return
    origin = request.headers.get("Origin")
    if origin and origin not in ("https://" + request.host, "http://" + request.host):
        abort(403)
    if request.method == "POST":
        if request.headers.get("X-Studio") != "local" or not request.is_json:
            abort(403)
        now = time.monotonic()
        with LOCK:
            ip = request.remote_addr
            if len(RATE) > 4096:
                RATE.clear()
            recent = RATE[ip] = [t for t in RATE.get(ip, []) if t > now-60]
            if len(recent) >= 30:
                abort(429)
            recent.append(now)
    val = request.cookies.get(COOKIE, "")
    if not engine.re.fullmatch("[a-f0-9]{64}", val):
        g.new = val = secrets.token_hex(32)
    g.owner = hashlib.sha256(val.encode()).hexdigest()
    if PRIVATE and request.path not in ("/", "/studio.js", "/studio.css", "/auth"):
        credential = request.cookies.get(COOKIE+"_auth", "")
        if not secrets.compare_digest(credential, signature(val)):
            abort(401)


def signature(val):
    import hmac
    return hmac.new(TOKEN.encode(), val.encode(), "sha256").hexdigest()


def setcookie(response, name, value, age):
    response.set_cookie(name, value, secure=SECURE, httponly=True, samesite="Strict", max_age=age)


@web.after_request
def protect(res):
    if hasattr(g, "new"):
        setcookie(res, COOKIE, g.new, TTL)
    res.headers.update({
        "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'",
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()"})
    return res


@web.errorhandler(Exception)
def error(exc):
    if isinstance(exc, HTTPException):
        return jsonify(error=exc.description), exc.code
    if isinstance(exc, (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError)):
        return jsonify(error="Check field types, limits and file formats."), 400
    if isinstance(exc, subprocess.TimeoutExpired):
        return jsonify(error="Run timed out. Reduce the batch size."), 408
    web.logger.error("Operation failed (%s)", type(exc).__name__)
    return jsonify(error="Could not finish this operation."), 500


@web.get("/healthz")
def health():
    with closing(db()) as con:
        con.execute("SELECT 1").fetchone()
    ready = study.ready()
    return jsonify(status="ready" if ready else "assets missing", project=engine.PROJECT,
                   uptime=int(time.monotonic()-BOOT)), 200 if ready else 503


@web.post("/auth")
def auth():
    key = request.get_json().get("key", "")
    if not isinstance(key, str) or not secrets.compare_digest(key.encode(), TOKEN.encode()):
        abort(401)
    res = jsonify(ok=True)
    setcookie(res, COOKIE+"_auth", signature(getattr(g, "new", request.cookies.get(COOKIE))), 28800)
    return res


@web.post("/logout")
def logout():
    res = jsonify(ok=True)
    res.delete_cookie(COOKIE+"_auth")
    res.delete_cookie(COOKIE)
    return res


@web.get("/")
@web.get("/studio.css")
@web.get("/studio.js")
def public():
    return send_file(ROOT / "frontend" / ("studio.html" if request.path == "/" else request.path[1:]))


@web.get("/config")
def config():
    with LOCK, closing(db()) as con, con:
        clean(con)
        history = [engine.load(STORE/g.owner/key/"record.json") for (key,) in con.execute(
            "SELECT id FROM runs WHERE owner=? ORDER BY ts DESC,rowid DESC LIMIT 80", (g.owner,))
            if (STORE/g.owner/key/"record.json").exists()]
    return jsonify(defaults=engine.configuration(), sample=engine.load(ROOT/"example-results/report.json"),
                   history=history, study=study.INFO, private=PRIVATE,
                   demo=os.getenv("PUBLIC_DEMO")=="1" and not PRIVATE,
                   preview=engine.load(ROOT/"reference.json") if (ROOT/"reference.json").exists() else None)


def owned(con, key):
    if not isinstance(key, str) or not con.execute("SELECT 1 FROM runs WHERE owner=? AND id=? AND ts>?",
                                                  (g.owner,key,time.time()-TTL)).fetchone():
        abort(404)
    engine.RUNS = STORE/g.owner
    return engine.directory(key)


def describe(folder):
    if (folder/"study.json").exists():
        return engine.load(folder/"study.json")
    return engine.describe(folder)


@web.get("/run/<key>")
def show(key):
    with LOCK, closing(db()) as con:
        return jsonify(describe(owned(con, key)))


@web.get("/file/<key>/<name>")
def artifact(key, name):
    with LOCK, closing(db()) as con:
        folder = owned(con, key)
        if name in describe(folder)["files"] and engine.re.fullmatch(r"[\w.-]+", name):
            target = folder/"result"/name
            if target.is_file() and target.resolve().is_relative_to(folder.resolve()):
                return send_file(target, as_attachment=target.suffix != ".png", conditional=False)
        if engine.PROJECT == 5 and name.isdigit() and not (folder/"study.json").exists():
            items = engine.load(folder/"result"/"report.json")["predictions"]
            if int(name) < len(items):
                image = Path(items[int(name)]["image"]).resolve()
                if image.is_relative_to(folder.resolve()) and image.suffix.lower() in {".jpg",".png",".jpeg"}:
                    return send_file(image)
        abort(404)


@web.post("/erase")
def erase():
    with LOCK, closing(db()) as con, con:
        key = request.get_json()["id"]
        shutil.rmtree(owned(con, key))
        con.execute("DELETE FROM runs WHERE owner=? AND id=?", (g.owner,key))
        return jsonify(ok=True)


@web.post("/review")
def review():
    if not hasattr(engine,"review"):
        abort(404)
    body = request.get_json()
    with LOCK, closing(db()) as con:
        folder = owned(con,body["id"])
        if (folder/"study.json").exists():
            if engine.PROJECT != 5:
                abort(400)
            return jsonify(study.review(folder, body))
        return jsonify(engine.review(body["id"],body))


@web.post("/run")
@web.post("/study")
def run():
    body = request.get_json()
    if not isinstance(body,dict) or body.get("project") != engine.PROJECT:
        abort(400)
    if not LOCK.acquire(blocking=False):
        abort(503, "Another job is running. Try again shortly.")
    try:
        with closing(db()) as con, con:
            clean(con)
            engine.RUNS = STORE/g.owner
            root = engine.RUNS
            if con.execute("SELECT count(*) FROM runs WHERE owner=?", (g.owner,)).fetchone()[0] >= 50:
                abort(409, "Delete an old run before starting a new one.")
            if con.execute("SELECT count(*) FROM runs").fetchone()[0] >= 500 or shutil.disk_usage(STORE).free < 134217728:
                abort(507)
            before = set(root.glob("*"))
            try:
                if request.path == "/study":
                    result = study.execute(root, body)
                else:
                    args = body["inputs"]
                    if not isinstance(args,dict) or any(isinstance(v,list) and len(v)>96 for v in args.values()):
                        abort(400)
                    if not PRIVATE and os.getenv("PUBLIC_DEMO") == "1":
                        abort(403, "Custom uploads require a private deployment.")
                    result = engine.execute(engine.PROJECT,args)
                response = jsonify(result)
                con.execute("INSERT INTO runs VALUES(?,?,?,?)",(g.owner,result["id"],request.path,int(time.time())))
                return response
            except Exception:
                for item in set(root.glob("*")) - before:
                    if item.is_dir():
                        shutil.rmtree(item,ignore_errors=True)
                raise
    finally:
        LOCK.release()


if __name__ == "__main__":
    from waitress import serve
    host = os.getenv("HOST","127.0.0.1")
    if host not in ("localhost","127.0.0.1") and len(TOKEN)<24 and os.getenv("PUBLIC_DEMO")!="1":
        raise SystemExit("Set WORKSPACE_KEY with at least 24 random characters for remote use.")
    if not study.ready():
        raise SystemExit("Run python fetch_assets.py before starting.")
    serve(web, host=host, port=int(os.getenv("PORT",8925)), threads=6, channel_timeout=180,
          max_request_body_size=17*1024*1024, expose_tracebacks=False)
