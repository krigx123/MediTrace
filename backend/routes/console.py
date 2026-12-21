"""In-browser database terminal for inspectors (demo / teaching tool).

POST /api/console/sql    {"sql": "..."}  runs statements on a MySQL session of its own, kept per user,
                          so variables such as SET @b = ... persist between commands, just like the
                          `mysql` command-line client, and answers with output in the same format.
POST /api/console/mongo  {"cmd": "db.scan_logs.find({...}).limit(5)"}  read-only mongosh-style queries.
POST /api/console/reset  closes the user's MySQL session.
GET  /api/console/status whether the console is enabled, server versions, latest batch number.

Safety: inspector accounts only; can be switched off with MEDITRACE_DEV_CONSOLE=0; statements that
touch the server itself (SHUTDOWN, DROP DATABASE, users and grants, files) are refused; every command
is logged to MongoDB `console_log`.
"""
import json
import os
import re
import threading
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pymysql
import pymysql.err
from bson import ObjectId, json_util
from flask import Blueprint, g, jsonify, request

import config
from db import mongo
from security import inspector_only

bp = Blueprint("console", __name__, url_prefix="/api/console")

ENABLED = os.environ.get("MEDITRACE_DEV_CONSOLE", "1").lower() not in ("0", "false", "no", "off")
IDLE_SECONDS = 30 * 60
MAX_ROWS = 500
_sessions = {}
_sessions_lock = threading.Lock()

# ---------- keep the SQLSTATE that PyMySQL normally drops, so errors print as ERROR 1644 (45000): ... ----------
_orig_raise = pymysql.err.raise_mysql_exception


def _raise_with_state(data):
    state = data[4:9].decode("ascii", "replace") if len(data) > 9 and data[3:4] == b"#" else "HY000"
    try:
        _orig_raise(data)
    except pymysql.err.MySQLError as e:
        e.sqlstate = state
        raise


pymysql.err.raise_mysql_exception = _raise_with_state

BLOCKED = [
    (r"^\s*shutdown\b", "SHUTDOWN"),
    (r"^\s*drop\s+(database|schema)\b", "DROP DATABASE"),
    (r"^\s*(create|drop|alter|rename)\s+user\b", "user management"),
    (r"^\s*(grant|revoke)\b", "GRANT / REVOKE"),
    (r"^\s*set\s+(global|persist)\b", "SET GLOBAL"),
    (r"\binto\s+(outfile|dumpfile)\b", "writing files"),
    (r"^\s*load\s+(data|xml)\b|\bload_file\s*\(", "reading files"),
    (r"^\s*(install|uninstall)\s+(plugin|component)\b", "plugins"),
    (r"^\s*kill\b", "KILL"),
]
NUMERIC_TYPES = {0, 1, 2, 3, 4, 5, 8, 9, 13, 16, 246}


def _enabled():
    if not ENABLED:
        return jsonify(error="The database terminal is turned off (MEDITRACE_DEV_CONSOLE=0)."), 403
    return None


def _log(kind, text, ok):
    try:
        mongo().console_log.insert_one({"user_id": g.user["user_id"], "username": g.user["username"], "kind": kind,
                                        "command": text[:4000], "ok": ok, "at": datetime.now(timezone.utc)})
    except Exception:  # noqa: BLE001 - logging must never break the console
        pass


# ---------- MySQL session per user ----------
def _connect():
    conn = pymysql.connect(host=config.MYSQL["host"], port=config.MYSQL["port"], user=config.MYSQL_ROOT_USER,
                           password=config.MYSQL_ROOT_PASSWORD, database=config.MYSQL["database"],
                           autocommit=True, charset="utf8mb4", read_timeout=60, write_timeout=60)
    with conn.cursor() as cur:
        cur.execute("SET SESSION max_execution_time = 20000")
        cur.execute("SET @app_user_id = %s", (g.user["user_id"],))
    return conn


def _session():
    now = time.time()
    with _sessions_lock:
        for uid in [u for u, s in _sessions.items() if now - s["last"] > IDLE_SECONDS]:
            try:
                _sessions.pop(uid)["conn"].close()
            except Exception:  # noqa: BLE001
                pass
        s = _sessions.get(g.user["user_id"])
        if s is None:
            s = {"conn": None, "lock": threading.Lock(), "last": now, "delimiter": ";", "started": now}
            _sessions[g.user["user_id"]] = s
        s["last"] = now
    return s


# ---------- splitting input into statements like the mysql client ----------
def split_statements(text, delimiter=";"):
    """Returns ([(statement, terminator)], delimiter, leftover). terminator is ';' (or the custom delimiter),
    '\\G' (vertical output) or 'cmd' for client commands such as USE / DELIMITER / HELP."""
    out, buf, i, n = [], [], 0, len(text)
    quote = None
    while i < n:
        ch = text[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and quote != "`" and i + 1 < n:
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if not "".join(buf).strip():
            line_end = text.find("\n", i)
            line_end = n if line_end < 0 else line_end
            line = text[i:line_end].strip()
            m = re.match(r"(?i)^delimiter\s+(\S+)$", line)
            if m:
                delimiter = m.group(1)
                out.append((f"DELIMITER {delimiter}", "cmd"))
                buf, i = [], line_end + 1
                continue
            # client commands: up to the end of the line or the next ';'
            m = re.match(r"(?i)\s*(use\s+[`\w$]+|help|\\h|\?|status|\\s|exit|quit|\\q|clear|\\c)\s*(;|\n|$)", text[i:line_end + 1])
            if m:
                out.append((m.group(1).strip(), "cmd"))
                buf, i = [], i + m.end()
                continue
        if ch in ("'", '"', "`"):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if text.startswith("--", i) and (i + 2 >= n or text[i + 2] in " \t\n") or ch == "#":
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if text.startswith(delimiter, i):
            stmt = "".join(buf).strip()
            if stmt:
                out.append((stmt, delimiter))
            buf, i = [], i + len(delimiter)
            continue
        if text.startswith("\\G", i) or text.startswith("\\g", i):
            stmt = "".join(buf).strip()
            if stmt:
                out.append((stmt, "\\G" if text[i + 1] == "G" else delimiter))
            buf, i = [], i + 2
            continue
        buf.append(ch)
        i += 1
    return out, delimiter, "".join(buf).strip()


# ---------- formatting exactly like the mysql client ----------
def cell(v):
    if v is None:
        return "NULL"
    if isinstance(v, (bytes, bytearray)):
        try:
            return v.decode("utf-8")
        except UnicodeDecodeError:
            return "0x" + v.hex().upper()
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, timedelta):
        total = int(v.total_seconds())
        sign = "-" if total < 0 else ""
        total = abs(total)
        return f"{sign}{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}"
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, (dict, list)):
        return json.dumps(v)
    return str(v)


def table(cols, numeric, rows):
    data = [[cell(v) for v in r] for r in rows]
    widths = [max([len(c)] + [len(r[i]) for r in data]) for i, c in enumerate(cols)]
    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    line = lambda vals, head=False: "|" + "|".join(  # noqa: E731
        f" {v.rjust(w) if (numeric[i] and not head) else v.ljust(w)} " for i, (v, w) in enumerate(zip(vals, widths))) + "|"
    return "\n".join([sep, line(cols, True), sep] + [line(r) for r in data] + [sep])


def vertical(cols, rows):
    w = max(len(c) for c in cols)
    parts = []
    for k, r in enumerate(rows, 1):
        parts.append(f"{'*' * 27} {k}. row {'*' * 27}")
        parts += [f"{c.rjust(w)}: {cell(v)}" for c, v in zip(cols, r)]
    return "\n".join(parts)


def secs(t0):
    return f"({time.time() - t0:.2f} sec)"


def run_statement(cur, stmt, term):
    t0 = time.time()
    for pattern, what in BLOCKED:
        if re.search(pattern, stmt, re.I):
            return {"kind": "error", "text": f"ERROR: {what} is not allowed in the web terminal. Use the mysql client for server administration."}
    cur.execute(stmt)
    if cur.description:
        cols = [d[0] for d in cur.description]
        numeric = [d[1] in NUMERIC_TYPES for d in cur.description]
        rows = cur.fetchmany(MAX_ROWS + 1)
        more = len(rows) > MAX_ROWS
        rows = rows[:MAX_ROWS]
        if not rows:
            return {"kind": "rows", "text": f"Empty set {secs(t0)}"}
        body = vertical(cols, rows) if term == "\\G" else table(cols, numeric, rows)
        n = len(rows)
        tail = f"{n} row{'s' if n != 1 else ''} in set {secs(t0)}"
        if more:
            tail += f"\n(showing the first {MAX_ROWS} rows only)"
        warn = cur.connection.warning_count if hasattr(cur.connection, "warning_count") else 0
        if warn:
            tail = tail.replace(" in set", f" in set, {warn} warning{'s' if warn != 1 else ''}")
        return {"kind": "rows", "text": body + "\n" + tail}
    n = cur.rowcount if cur.rowcount >= 0 else 0
    text = f"Query OK, {n} row{'s' if n != 1 else ''} affected {secs(t0)}"
    msg = getattr(cur._result, "message", None) if getattr(cur, "_result", None) else None
    if msg:
        text += "\n" + (msg.decode("utf-8", "replace") if isinstance(msg, bytes) else str(msg)).lstrip("(")
    return {"kind": "ok", "text": text}


HELP = """List of MediTrace web-terminal commands (MySQL mode):
  Any SQL statement ending with ;    run it (multi-line input continues with ->)
  ... \\G                            show the result vertically
  use <db>;                          change the default database
  DELIMITER //                       change the statement delimiter (for procedures / triggers)
  status                             show connection details
  clear   (or Ctrl+L)                clear the screen
  \\c      (or Ctrl+C)                cancel the statement being typed
  Up / Down                          command history
The session is your own: user variables (SET @b = ...) persist until you reset or are idle for 30 minutes."""


@bp.get("/status")
@inspector_only
def status():
    info = {"enabled": ENABLED}
    if not ENABLED:
        return jsonify(info)
    try:
        s = _session()
        with s["lock"]:
            if s["conn"] is None:
                s["conn"] = _connect()
            s["conn"].ping(reconnect=True)
            with s["conn"].cursor() as cur:
                cur.execute("SELECT VERSION(), DATABASE(), CURRENT_USER(), CONNECTION_ID()")
                ver, db_name, user, cid = cur.fetchone()
                cur.execute("SELECT batch_no FROM BATCH ORDER BY batch_id DESC LIMIT 1")
                last = cur.fetchone()
        info.update(mysql_version=ver, database=db_name, mysql_user=user, connection_id=cid,
                    latest_batch=last[0] if last else None, delimiter=s["delimiter"])
    except Exception as e:  # noqa: BLE001
        info["mysql_error"] = str(e)
    try:
        info["mongo_collections"] = sorted(mongo().list_collection_names())
        info["mongo_version"] = mongo().client.server_info().get("version")
    except Exception as e:  # noqa: BLE001
        info["mongo_error"] = str(e)
    return jsonify(info)


@bp.post("/sql")
@inspector_only
def run_sql():
    blocked = _enabled()
    if blocked:
        return blocked
    text = ((request.get_json(silent=True) or {}).get("sql") or "")
    if len(text) > 20000:
        return jsonify(error="Input too long"), 400
    s = _session()
    blocks = []
    with s["lock"]:
        stmts, s["delimiter"], leftover = split_statements(text, s["delimiter"])
        if leftover:
            stmts.append((leftover, s["delimiter"]))
        try:
            if s["conn"] is None:
                s["conn"] = _connect()
            s["conn"].ping(reconnect=True)
        except pymysql.err.MySQLError as e:
            s["conn"] = None
            return jsonify(blocks=[{"kind": "error", "text": f"ERROR {e.args[0]} ({getattr(e, 'sqlstate', 'HY000')}): {e.args[-1]}"}])
        for stmt, term in stmts:
            if term == "cmd":
                low = stmt.lower()
                if low.startswith("delimiter"):
                    continue
                if low in ("help", "\\h", "?"):
                    blocks.append({"kind": "info", "text": HELP})
                elif low in ("clear", "\\c"):
                    blocks.append({"kind": "clear", "text": ""})
                elif low in ("exit", "quit", "\\q"):
                    s["conn"].close()
                    s["conn"] = None
                    blocks.append({"kind": "info", "text": "Bye. (A new session starts with your next command.)"})
                    break
                elif low in ("status", "\\s"):
                    with s["conn"].cursor() as cur:
                        cur.execute("SELECT CONNECTION_ID(), CURRENT_USER(), DATABASE(), VERSION(), @@hostname")
                        cid, user, db_name, ver, host = cur.fetchone()
                    blocks.append({"kind": "info", "text": (
                        "--------------\nmysql  Ver 8 (MediTrace web terminal)\n\n"
                        f"Connection id:\t\t{cid}\nCurrent database:\t{db_name}\nCurrent user:\t\t{user}\n"
                        f"Server version:\t\t{ver}\nServer host:\t\t{host}\nDelimiter:\t\t{s['delimiter']}\n"
                        f"Session started:\t{datetime.fromtimestamp(s['started']).strftime('%H:%M:%S')}\n--------------")})
                elif low.startswith("use "):
                    with s["conn"].cursor() as cur:
                        try:
                            cur.execute(f"USE `{stmt[4:].strip().strip('`;')}`")
                            blocks.append({"kind": "ok", "text": "Database changed"})
                        except pymysql.err.MySQLError as e:
                            blocks.append({"kind": "error", "text": f"ERROR {e.args[0]} ({getattr(e, 'sqlstate', 'HY000')}): {e.args[-1]}"})
                continue
            try:
                with s["conn"].cursor() as cur:
                    blocks.append(run_statement(cur, stmt, term))
                _log("sql", stmt, True)
            except pymysql.err.MySQLError as e:
                code = e.args[0] if e.args else 0
                msg = e.args[-1] if e.args else str(e)
                blocks.append({"kind": "error", "text": f"ERROR {code} ({getattr(e, 'sqlstate', 'HY000')}): {msg}"})
                _log("sql", stmt, False)
                if isinstance(e, (pymysql.err.OperationalError, pymysql.err.InterfaceError)) and code in (2006, 2013, 0):
                    s["conn"] = None
        return jsonify(blocks=blocks, delimiter=s["delimiter"])


@bp.post("/reset")
@inspector_only
def reset():
    with _sessions_lock:
        s = _sessions.pop(g.user["user_id"], None)
    if s and s["conn"]:
        try:
            s["conn"].close()
        except Exception:  # noqa: BLE001
            pass
    return jsonify(ok=True)


# ---------- read-only mongosh-style queries ----------
READ_METHODS = {"find", "findOne", "countDocuments", "estimatedDocumentCount", "aggregate", "distinct", "getIndexes"}
CHAIN_METHODS = {"sort", "limit", "skip", "pretty", "count", "toArray", "projection"}


def js_to_json(src):
    """Turns mongosh-style JavaScript object literals into JSON (bare keys, single quotes, ISODate, ObjectId)."""
    out, i, n = [], 0, len(src)
    while i < n:
        ch = src[i]
        if ch in "'\"":
            j, buf = i + 1, []
            while j < n and src[j] != ch:
                if src[j] == "\\" and j + 1 < n:
                    buf.append(src[j: j + 2])
                    j += 2
                    continue
                buf.append(src[j])
                j += 1
            s = "".join(buf)
            if ch == "'":
                s = s.replace('\\\'', "'").replace('"', '\\"')
            out.append('"' + s + '"')
            i = j + 1
            continue
        m = re.match(r"(?:new\s+)?(ISODate|Date)\(\s*(['\"])(.*?)\2\s*\)", src[i:])
        if m:
            out.append(json.dumps({"$date": m.group(3) if "T" in m.group(3) else m.group(3) + "T00:00:00Z"}))
            i += m.end()
            continue
        m = re.match(r"(?:new\s+)?Date\(\s*\)", src[i:])
        if m:
            out.append(json.dumps({"$date": datetime.now(timezone.utc).isoformat()}))
            i += m.end()
            continue
        m = re.match(r"ObjectId\(\s*(['\"])([0-9a-fA-F]{24})\1\s*\)", src[i:])
        if m:
            out.append(json.dumps({"$oid": m.group(2)}))
            i += m.end()
            continue
        m = re.match(r"([A-Za-z_$][\w$.]*)(\s*):", src[i:])
        if m and (not out or out[-1].rstrip()[-1:] in "{,"):
            out.append(f'"{m.group(1)}"{m.group(2)}:')
            i += m.end()
            continue
        out.append(ch)
        i += 1
    text = "".join(out)
    text = re.sub(r",\s*([}\]])", r"\1", text)
    return text


def parse_args(s):
    s = s.strip()
    if not s:
        return []
    return json_util.loads("[" + js_to_json(s) + "]")


def split_calls(chain):
    """'find({...}).sort({a:1}).limit(5)' -> [('find', '{...}'), ('sort', '{a:1}'), ('limit', '5')]"""
    calls, i, n = [], 0, len(chain)
    while i < n:
        m = re.match(r"\.?\s*([A-Za-z]+)\s*\(", chain[i:])
        if not m:
            raise ValueError(f"Unexpected text near: {chain[i:i + 30]}")
        name = m.group(1)
        j, depth, quote = i + m.end(), 1, None
        start = j
        while j < n and depth:
            c = chain[j]
            if quote:
                if c == "\\":
                    j += 1
                elif c == quote:
                    quote = None
            elif c in "'\"":
                quote = c
            elif c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
            j += 1
        if depth:
            raise ValueError("Unbalanced brackets")
        calls.append((name, chain[start: j - 1]))
        i = j
        while i < n and chain[i] in " \t\n;":
            i += 1
    return calls


def js_repr(v, indent=0):
    pad, pad2 = "  " * indent, "  " * (indent + 1)
    if isinstance(v, dict):
        if not v:
            return "{}"
        items = []
        for k, x in v.items():
            key = k if re.match(r"^[A-Za-z_$][\w$]*$", k) else f"'{k}'"
            items.append(f"{pad2}{key}: {js_repr(x, indent + 1)}")
        return "{\n" + ",\n".join(items) + f"\n{pad}}}"
    if isinstance(v, list):
        if not v:
            return "[]"
        if all(not isinstance(x, (dict, list)) for x in v) and len(v) <= 8:
            return "[ " + ", ".join(js_repr(x) for x in v) + " ]"
        return "[\n" + ",\n".join(pad2 + js_repr(x, indent + 1) for x in v) + f"\n{pad}]"
    if isinstance(v, ObjectId):
        return f"ObjectId('{v}')"
    if isinstance(v, datetime):
        return f"ISODate('{v.replace(tzinfo=None).isoformat(timespec='milliseconds')}Z')"
    if isinstance(v, (bytes, bytearray)):
        return f"Binary(<{len(v)} bytes, encrypted>)"
    if isinstance(v, str):
        s = v if len(v) <= 300 else v[:300] + "…"
        return "'" + s.replace("'", "\\'") + "'"
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    return str(v)


def strip_binary(doc):
    if isinstance(doc, dict):
        return {k: strip_binary(v) for k, v in doc.items()}
    if isinstance(doc, list):
        return [strip_binary(v) for v in doc]
    if hasattr(doc, "__class__") and doc.__class__.__name__ == "Binary":
        return bytes(doc)
    return doc


@bp.post("/mongo")
@inspector_only
def run_mongo():
    blocked = _enabled()
    if blocked:
        return blocked
    cmd = ((request.get_json(silent=True) or {}).get("cmd") or "").strip().rstrip(";").strip()
    db = mongo()
    t0 = time.time()
    try:
        if cmd in ("show collections", "show tables", "db.getCollectionNames()"):
            text = "\n".join(sorted(db.list_collection_names()))
        elif cmd in ("show dbs", "show databases"):
            text = f"{db.name}  (the MediTrace database; other databases are hidden)"
        elif cmd in ("db", "db.getName()"):
            text = db.name
        elif cmd.startswith("use "):
            text = f"already on db {db.name} (the web terminal is limited to the MediTrace database)"
        elif cmd in ("help", "it"):
            text = ("Read-only mongosh commands:\n  show collections\n  db.<collection>.find(<filter>, <projection>).sort({..}).limit(n)\n"
                    "  db.<collection>.findOne(<filter>)\n  db.<collection>.countDocuments(<filter>)\n"
                    "  db.<collection>.aggregate([ ...stages ])\n  db.<collection>.distinct('<field>', <filter>)\n"
                    "  db.<collection>.getIndexes()\nExample: db.scan_logs.find({ result: 'TAMPERED' }).sort({ scanned_at: -1 }).limit(3)")
        else:
            m = re.match(r"^db\.([A-Za-z_][\w.]*?)\.([A-Za-z]+\s*\(.*)$", cmd, re.S)
            if not m:
                raise ValueError("Use db.<collection>.<method>(...), 'show collections' or 'help'")
            coll = db[m.group(1)]
            calls = split_calls(m.group(2))
            method, raw = calls[0]
            if method not in READ_METHODS:
                raise ValueError(f"db.collection.{method}() is not available: the web terminal is read-only for MongoDB")
            args = parse_args(raw)
            mods = {}
            for name, a in calls[1:]:
                if name not in CHAIN_METHODS:
                    raise ValueError(f".{name}() is not supported here")
                mods[name] = parse_args(a)
            if method == "find":
                cur = coll.find(args[0] if args else {}, args[1] if len(args) > 1 else None)
                if "sort" in mods and mods["sort"]:
                    cur = cur.sort(list(mods["sort"][0].items()))
                if "skip" in mods and mods["skip"]:
                    cur = cur.skip(int(mods["skip"][0]))
                if "count" in mods:
                    text = str(coll.count_documents(args[0] if args else {}))
                else:
                    limit = int(mods["limit"][0]) if mods.get("limit") else 20
                    docs = [strip_binary(d) for d in cur.limit(min(limit, 200))]
                    text = "[\n" + ",\n".join("  " + js_repr(d, 1) for d in docs) + "\n]" if docs else "[]"
                    if not mods.get("limit") and len(docs) == 20:
                        text += "\n(first 20 documents; add .limit(n) for more)"
            elif method == "findOne":
                d = coll.find_one(args[0] if args else {}, args[1] if len(args) > 1 else None)
                text = js_repr(strip_binary(d)) if d else "null"
            elif method == "countDocuments":
                text = str(coll.count_documents(args[0] if args else {}))
            elif method == "estimatedDocumentCount":
                text = str(coll.estimated_document_count())
            elif method == "distinct":
                text = js_repr(coll.distinct(args[0], args[1] if len(args) > 1 else None))
            elif method == "getIndexes":
                text = js_repr([dict(v, name=k) for k, v in coll.index_information().items()])
            else:  # aggregate
                pipeline = args[0] if args else []
                if any(("$out" in st or "$merge" in st) for st in pipeline):
                    raise ValueError("$out / $merge are not allowed: the web terminal is read-only for MongoDB")
                docs = [strip_binary(d) for d in coll.aggregate(pipeline + [{"$limit": 200}])]
                text = "[\n" + ",\n".join("  " + js_repr(d, 1) for d in docs) + "\n]" if docs else "[]"
        _log("mongo", cmd, True)
        return jsonify(blocks=[{"kind": "rows", "text": text, "ms": int((time.time() - t0) * 1000)}])
    except Exception as e:  # noqa: BLE001
        _log("mongo", cmd, False)
        label = "MongoServerError" if "pymongo" in type(e).__module__ else "Error"
        return jsonify(blocks=[{"kind": "error", "text": f"{label}: {e}"}])


