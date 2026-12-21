import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";

const FP = "SHA2(CONCAT_WS('|', batch_no, medicine_id, mfg_date, expiry_date, quantity_produced), 256)";

// Ready-made commands. {b} is replaced by the batch number typed in the side panel.
const SQL_PRESETS = [
  { group: "Tamper demo (run in order)", items: [
    { id: "set", label: "Set @b to this batch", note: "Store the batch number in a session variable so the next commands can use it.",
      sql: "SET @b = '{b}';\nSELECT @b AS batch;" },
    { id: "A1", label: "A1 · Show the batch row", note: "The row the app inserted when the manufacturer registered the batch.",
      sql: "SELECT batch_id, batch_no, medicine_id, mfg_date, expiry_date, quantity_produced, status, registered_at\nFROM BATCH WHERE batch_no = @b;" },
    { id: "A3", label: "A3 · Batch joined with its medicine", note: "View v_batch_status: days_to_expiry and expiry_status are derived, not stored (3NF).",
      sql: "SELECT batch_no, brand_name, generic_name, schedule_code, days_to_expiry, expiry_status\nFROM v_batch_status WHERE batch_no = @b;" },
    { id: "A6", label: "A6 · Fingerprint check (1 = genuine)", note: "Recompute the SHA-256 fingerprint in MySQL and compare it with the stored one.",
      sql: `SELECT batch_no, LEFT(batch_hash, 20) AS stored_hash,\n       LEFT(${FP}, 20) AS recomputed_hash,\n       batch_hash = ${FP} AS fingerprint_ok\nFROM BATCH WHERE batch_no = @b;` },
    { id: "B1", label: "B1 · Tamper: extend expiry +1 year", danger: true, note: "An insider edits the expiry date directly in MySQL. The database accepts it.",
      sql: "UPDATE BATCH SET expiry_date = expiry_date + INTERVAL 1 YEAR WHERE batch_no = @b;\nSELECT batch_no, expiry_date AS new_expiry_date FROM BATCH WHERE batch_no = @b;" },
    { id: "B2", label: "B2 · Fingerprint check again (0 = tampered)", note: "The data no longer matches its fingerprint. Open the verify page: TAMPERED.",
      sql: `SELECT batch_no, LEFT(batch_hash, 20) AS stored_hash,\n       LEFT(${FP}, 20) AS recomputed_hash,\n       batch_hash = ${FP} AS fingerprint_ok\nFROM BATCH WHERE batch_no = @b;` },
    { id: "B3", label: "B3 · Cover-up: rewrite the hash", danger: true, note: "Try to overwrite the stored hash to match. Trigger trg_batch_immutable blocks it (ERROR 1644).",
      sql: `UPDATE BATCH SET batch_hash = ${FP}\nWHERE batch_no = @b;` },
    { id: "R", label: "Restore original expiry", note: "Undo B1. The fingerprint matches again and the verify page shows GENUINE.",
      sql: `UPDATE BATCH SET expiry_date = expiry_date - INTERVAL 1 YEAR WHERE batch_no = @b;\nSELECT batch_no, expiry_date, batch_hash = ${FP} AS fingerprint_ok FROM BATCH WHERE batch_no = @b;` },
  ] },
  { group: "Explore the database", items: [
    { label: "SHOW TABLES", sql: "SHOW TABLES;" },
    { label: "DESCRIBE BATCH", sql: "DESCRIBE BATCH;" },
    { label: "Triggers", sql: "SELECT TRIGGER_NAME, EVENT_MANIPULATION AS event, EVENT_OBJECT_TABLE AS `table`, ACTION_TIMING AS timing\nFROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE();" },
    { label: "Custody trail of @b", sql: "SELECT t.transfer_id, f.org_name AS from_org, r.org_name AS to_org, t.quantity, t.transfer_time, LEFT(t.tx_hash, 18) AS tx\nFROM CUSTODY_TRANSFER t JOIN ORGANIZATIONS f ON f.org_id = t.from_org_id JOIN ORGANIZATIONS r ON r.org_id = t.to_org_id\nJOIN BATCH b ON b.batch_id = t.batch_id WHERE b.batch_no = @b ORDER BY t.transfer_time;" },
    { label: "Who holds @b now", sql: "SELECT o.org_name, o.org_type, s.quantity_available\nFROM STOCK s JOIN ORGANIZATIONS o ON o.org_id = s.org_id JOIN BATCH b ON b.batch_id = s.batch_id\nWHERE b.batch_no = @b AND s.quantity_available > 0;" },
    { label: "All batches (vertical \\G)", sql: "SELECT batch_no, medicine_id, expiry_date, status FROM BATCH ORDER BY batch_id DESC LIMIT 3\\G" },
  ] },
];

const MONGO_PRESETS = [
  { label: "show collections", cmd: "show collections" },
  { label: "Latest scans", cmd: "db.scan_logs.find({}, { _id: 0, batch_no: 1, result: 1, reason: 1, scanned_at: 1 }).sort({ scanned_at: -1 }).limit(5)" },
  { label: "Scans of this batch", cmd: "db.scan_logs.find({ batch_no: '{b}' }, { _id: 0, result: 1, db_hash: 1, recomputed_hash: 1, chain_hash: 1, scanned_at: 1 }).sort({ scanned_at: -1 }).limit(3)" },
  { label: "Scans by result", cmd: "db.scan_logs.aggregate([ { $group: { _id: '$result', scans: { $sum: 1 } } }, { $sort: { scans: -1 } } ])" },
  { label: "Nearest orgs ($geoNear)", cmd: "db.organization_geo.aggregate([ { $geoNear: { near: { type: 'Point', coordinates: [77.5946, 12.9716] }, distanceField: 'metres', spherical: true } }, { $project: { _id: 0, name: 1, org_type: 1, metres: { $round: ['$metres', 0] } } }, { $limit: 5 } ])" },
  { label: "Cached OSM places", cmd: "db.osm_places.aggregate([ { $group: { _id: '$category', places: { $sum: 1 } } } ])" },
  { label: "Terminal audit log", cmd: "db.console_log.find({}, { _id: 0, username: 1, kind: 1, command: 1, ok: 1, at: 1 }).sort({ at: -1 }).limit(5)" },
];

const CLIENT_CMD = /^\s*(use\s+\S+|help|\\h|\?|status|\\s|exit|quit|\\q|clear|\\c|delimiter\s+\S+)\s*;?\s*$/i;

function sqlComplete(text, delimiter) {
  if (CLIENT_CMD.test(text.split("\n")[0]) && !text.includes("\n")) return true;
  const stripped = text
    .replace(/'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`[^`]*`/g, "''")
    .replace(/\/\*[\s\S]*?\*\//g, " ").replace(/(--\s|#).*$/gm, "").trim();
  if (/'|"|`/.test(stripped.replace(/''/g, ""))) return false; // unterminated quote
  return stripped.endsWith(delimiter) || /\\[gG]$/.test(stripped) || stripped === "";
}

function balanced(text) {
  let depth = 0, q = null;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) { if (c === "\\") i++; else if (c === q) q = null; continue; }
    if (c === "'" || c === '"') q = c;
    else if ("([{".includes(c)) depth++;
    else if (")]}".includes(c)) depth--;
  }
  return depth <= 0 && !q;
}

export default function Terminal() {
  const [mode, setMode] = useState("sql");
  const [status, setStatus] = useState(null);
  const [lines, setLines] = useState({ sql: [], mongo: [] });
  const [buffer, setBuffer] = useState("");
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [delimiter, setDelimiter] = useState(";");
  const [batch, setBatch] = useState("");
  const [hist, setHist] = useState({ sql: [], mongo: [] });
  const [hi, setHi] = useState(-1);
  const scroller = useRef(null);
  const inputRef = useRef(null);

  const print = useCallback((m, items) => setLines((l) => ({ ...l, [m]: [...l[m], ...items] })), []);

  const banner = useCallback((s) => {
    const sql = s.mysql_error
      ? [{ t: "err", text: `ERROR 2003 (HY000): Can't connect to MySQL: ${s.mysql_error}` }]
      : [{ t: "info", text: `Welcome to the MediTrace web terminal (MySQL mode). Commands end with ; or \\G.\nConnected to database '${s.database}' as ${s.mysql_user}. Connection id: ${s.connection_id}\nServer version: ${s.mysql_version}\n\nThis is a live session on the same database the app uses. Type 'help;' for help, or use the buttons on the right.\n` }];
    const mongo = s.mongo_error
      ? [{ t: "err", text: `MongoNetworkError: ${s.mongo_error}` }]
      : [{ t: "info", text: `MediTrace web terminal (mongosh style, read-only)\nUsing MongoDB: ${s.mongo_version}   Database: meditrace\nCollections: ${(s.mongo_collections || []).join(", ")}\nType 'help' for help.\n` }];
    setLines({ sql, mongo });
  }, []);

  const loadStatus = useCallback(async () => {
    const s = await api("/console/status");
    setStatus(s);
    if (s.enabled) { banner(s); setDelimiter(s.delimiter || ";"); setBatch((b) => b || s.latest_batch || ""); }
  }, [banner]);
  useEffect(() => { loadStatus().catch((e) => setStatus({ enabled: false, error: e.message })); }, [loadStatus]);
  useEffect(() => { scroller.current?.scrollTo(0, scroller.current.scrollHeight); }, [lines, buffer, mode]);
  useEffect(() => { setBuffer(""); setInput(""); setHi(-1); inputRef.current?.focus(); }, [mode]);

  const prompt = (m = mode, cont = false) => (m === "sql" ? (cont ? "    -> " : "mysql> ") : (cont ? "... " : "meditrace> "));

  const execute = useCallback(async (m, text) => {
    setHist((h) => ({ ...h, [m]: [...h[m].filter((x) => x !== text), text].slice(-100) }));
    setBusy(true);
    try {
      const r = m === "sql" ? await api("/console/sql", { method: "POST", body: { sql: text } })
        : await api("/console/mongo", { method: "POST", body: { cmd: text } });
      if (r.delimiter) setDelimiter(r.delimiter);
      const out = [];
      for (const b of r.blocks) {
        if (b.kind === "clear") { setLines((l) => ({ ...l, [m]: [] })); continue; }
        out.push({ t: b.kind === "error" ? "err" : b.kind === "info" ? "info" : b.kind === "ok" ? "ok" : "out", text: b.text });
      }
      print(m, out.length ? [...out, { t: "gap" }] : []);
    } catch (e) {
      print(m, [{ t: "err", text: `ERROR: ${e.message}` }, { t: "gap" }]);
    } finally {
      setBusy(false);
      setTimeout(() => inputRef.current?.focus(), 0);
    }
  }, [print]);

  const submitLine = () => {
    const line = input;
    const full = buffer ? `${buffer}\n${line}` : line;
    print(mode, [{ t: "cmd", prompt: prompt(mode, !!buffer), text: line }]);
    setInput(""); setHi(-1);
    if (!full.trim()) { setBuffer(""); return; }
    if (mode === "sql" && /^\s*clear\s*;?\s*$/i.test(full)) { setLines((l) => ({ ...l, sql: [] })); setBuffer(""); return; }
    if (mode === "mongo" && /^\s*(clear|cls)\s*$/i.test(full)) { setLines((l) => ({ ...l, mongo: [] })); setBuffer(""); return; }
    const done = mode === "sql" ? sqlComplete(full, delimiter) : balanced(full);
    if (!done) { setBuffer(full); return; }
    setBuffer("");
    execute(mode, full);
  };

  const onKey = (e) => {
    if (e.key === "Enter") { e.preventDefault(); if (!busy) submitLine(); return; }
    if (e.ctrlKey && (e.key === "l" || e.key === "L")) { e.preventDefault(); setLines((l) => ({ ...l, [mode]: [] })); return; }
    if (e.ctrlKey && (e.key === "c" || e.key === "C") && !window.getSelection()?.toString()) {
      e.preventDefault(); print(mode, [{ t: "cmd", prompt: prompt(mode, !!buffer), text: `${input}^C` }]); setInput(""); setBuffer(""); return;
    }
    const h = hist[mode];
    if (e.key === "ArrowUp" && h.length) { e.preventDefault(); const i = hi < 0 ? h.length - 1 : Math.max(0, hi - 1); setHi(i); setInput(h[i].replace(/\n/g, " ")); }
    if (e.key === "ArrowDown" && hi >= 0) { e.preventDefault(); const i = hi + 1; if (i >= h.length) { setHi(-1); setInput(""); } else { setHi(i); setInput(h[i].replace(/\n/g, " ")); } }
  };

  // Clicking a button "types" the command into the terminal, then runs it
  const runPreset = async (m, text, note) => {
    if (busy) return;
    if (m !== mode) setMode(m);
    const cmd = text.replaceAll("{b}", batch.replace(/'/g, ""));
    const ls = cmd.split("\n");
    const items = [];
    if (note) items.push({ t: "note", text: `-- ${note}` });
    ls.forEach((l, i) => items.push({ t: "cmd", prompt: prompt(m, i > 0), text: l }));
    print(m, items);
    await execute(m, cmd);
  };

  const reset = async () => { await api("/console/reset", { method: "POST" }); setBuffer(""); await loadStatus(); };
  const copy = () => navigator.clipboard?.writeText(lines[mode].map((l) => (l.prompt || "") + (l.text || "")).join("\n"));

  if (!status) return <><h1>Database terminal</h1><div className="card">Connecting…</div></>;
  if (!status.enabled) return (
    <><h1>Database terminal</h1><div className="alert warn">{status.error || "The web terminal is turned off on this server. Set MEDITRACE_DEV_CONSOLE=1 for the backend and restart it."}</div></>
  );

  return (
    <>
      <h1>Database terminal</h1>
      <p className="muted">A live MySQL session (and read-only MongoDB shell) on the same databases the app uses, right in the browser. Type commands like in the <span className="mono">mysql</span> client, or click a button to type and run it.</p>
      <div className="term-layout">
        <div className="term-window" onClick={() => { if (!window.getSelection()?.toString()) inputRef.current?.focus(); }}>
          <div className="term-bar">
            <span className="term-dots"><i /><i /><i /></span>
            <div className="term-tabs">
              <button className={mode === "sql" ? "on" : ""} onClick={() => setMode("sql")}>mysql</button>
              <button className={mode === "mongo" ? "on" : ""} onClick={() => setMode("mongo")}>mongosh</button>
            </div>
            <span className="term-title">{mode === "sql" ? `${status.mysql_user || "root"} — meditrace — mysql ${status.mysql_version?.split("-")[0] || ""}` : `meditrace — mongosh ${status.mongo_version || ""}`}</span>
            <span className="term-actions">
              <button onClick={copy} title="Copy output">⧉</button>
              <button onClick={() => setLines((l) => ({ ...l, [mode]: [] }))} title="Clear (Ctrl+L)">⌫</button>
              {mode === "sql" && <button onClick={reset} title="Close and reopen the MySQL session">⟲</button>}
            </span>
          </div>
          <div className="term-screen" ref={scroller}>
            {lines[mode].map((l, i) => (l.t === "gap" ? <div key={i} className="t-gap" /> : (
              <div key={i} className={`t-${l.t}`}>{l.prompt && <span className="t-prompt">{l.prompt}</span>}{l.text}</div>
            )))}
            <div className="t-input-line">
              <span className="t-prompt">{busy ? "" : prompt(mode, !!buffer)}</span>
              {busy ? <span className="t-busy">running…</span> : (
                <input ref={inputRef} className="t-input" value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={onKey}
                  spellCheck={false} autoComplete="off" autoCapitalize="off" aria-label="Terminal input" autoFocus />
              )}
            </div>
          </div>
        </div>

        <div className="card term-side">
          <label className="small muted">Batch number</label>
          <input className="mono" value={batch} onChange={(e) => setBatch(e.target.value.toUpperCase())} placeholder="e.g. DEMO-PCM-0001" />
          <div className="small muted" style={{ margin: "4px 0 10px" }}>Prefilled with the latest registered batch. Buttons use it.</div>
          <a className="btn secondary sm" href={`/verify/${encodeURIComponent(batch)}`} target="_blank" rel="noreferrer">Open verify page ↗</a>
          {SQL_PRESETS.map((g) => (
            <div key={g.group}>
              <div className="term-group">{g.group}</div>
              {g.items.map((p) => (
                <button key={p.label} className={`preset ${p.danger ? "danger" : ""}`} title={p.note || p.sql} disabled={busy || (!batch && p.sql.includes("{b}"))}
                  onClick={() => runPreset("sql", p.sql, p.note)}>{p.label}</button>
              ))}
            </div>
          ))}
          <div className="term-group">MongoDB (read-only)</div>
          {MONGO_PRESETS.map((p) => (
            <button key={p.label} className="preset" title={p.cmd} disabled={busy} onClick={() => runPreset("mongo", p.cmd)}>{p.label}</button>
          ))}
          <div className="small muted" style={{ marginTop: 10 }}>Inspector only. Every command is logged to MongoDB <span className="mono">console_log</span>. Server-level commands (DROP DATABASE, users, grants, files) are blocked.</div>
        </div>
      </div>
    </>
  );
}
