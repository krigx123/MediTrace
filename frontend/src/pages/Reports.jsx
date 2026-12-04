import { useEffect, useMemo, useState } from "react";
import { api, getToken, num } from "../api";
import { useAuth } from "../auth";
import { Badge, Field, Loading, useApi } from "../components/ui";

function fmtCell(v) {
  if (v == null) return "—";
  if (typeof v === "number") return Number.isInteger(v) ? num(v) : v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
  if (typeof v === "string" && /^\d{4}-\d{2}-\d{2}T/.test(v)) return v.replace("T", " ").slice(0, 19);
  return String(v);
}

export default function Reports() {
  const { user } = useAuth();
  const cat = useApi("/reports");
  const [sel, setSel] = useState(null);
  const [params, setParams] = useState({});
  const [res, setRes] = useState(null);
  const [err, setErr] = useState(null);
  const [fieldErr, setFieldErr] = useState({});
  const [busy, setBusy] = useState(false);
  const [showQuery, setShowQuery] = useState(false);

  const groups = useMemo(() => {
    const g = {};
    (cat.data || []).forEach((r) => { (g[r.category] = g[r.category] || []).push(r); });
    return g;
  }, [cat.data]);

  const choose = (r) => {
    setSel(r); setRes(null); setErr(null); setFieldErr({});
    setParams(Object.fromEntries(r.params.map((p) => [p.name, p.default ?? ""])));
  };
  useEffect(() => { if (cat.data && !sel && cat.data.length) choose(cat.data[0]); }, [cat.data]); // eslint-disable-line

  const validate = () => {
    const e = {};
    for (const p of sel.params) {
      const v = params[p.name];
      if (p.type === "int") {
        if (!/^-?\d+$/.test(String(v))) e[p.name] = "Whole number";
        else if ((p.min != null && Number(v) < p.min) || (p.max != null && Number(v) > p.max)) e[p.name] = `Between ${p.min} and ${p.max}`;
      } else if (p.type === "text" && !String(v || "").trim()) e[p.name] = "Required";
    }
    setFieldErr(e);
    return Object.keys(e).length === 0;
  };

  const run = async (e) => {
    e && e.preventDefault();
    if (!validate()) return;
    setBusy(true); setErr(null);
    try { setRes(await api(`/reports/${sel.id}`, { method: "POST", body: params })); }
    catch (x) { setErr(x.message); setFieldErr(x.fields || {}); setRes(null); }
    finally { setBusy(false); }
  };

  const csv = async () => {
    const r = await fetch(`/api/reports/${sel.id}/csv`, {
      method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${getToken()}` }, body: JSON.stringify(params),
    });
    if (!r.ok) { setErr("Export failed"); return; }
    const blob = await r.blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = `meditrace_${sel.id}.csv`; a.click();
    URL.revokeObjectURL(a.href);
  };

  return (
    <>
      <div className="no-print">
        <h1>Reports</h1>
        <p className="muted">Run predefined SQL (MySQL) and NoSQL (MongoDB) reports with your own parameters, then export to CSV or print / save as PDF.
          {user.role !== "INSPECTOR" && " Results are limited to your organisation."}</p>
      </div>
      <div className="grid report-layout">
        <div className="card no-print report-list">
          <Loading state={cat}>
            {Object.entries(groups).map(([g, items]) => (
              <div key={g} style={{ marginBottom: 12 }}>
                <div className="section-label">{g}</div>
                {items.map((r) => (
                  <button key={r.id} className={`report-item ${sel?.id === r.id ? "active" : ""}`} onClick={() => choose(r)}>
                    <span>{r.title}</span>
                    <Badge tone={r.store === "MySQL" ? "info" : "ok"}>{r.store}</Badge>
                  </button>
                ))}
              </div>
            ))}
          </Loading>
        </div>
        <div>
          {sel && (
            <div className="card no-print" style={{ marginBottom: 16 }}>
              <div className="row"><h2 style={{ margin: 0 }}>{sel.title}</h2><Badge tone={sel.store === "MySQL" ? "info" : "ok"}>{sel.store}</Badge></div>
              <p className="muted">{sel.description}</p>
              <form className="row" onSubmit={run} noValidate style={{ alignItems: "flex-end" }}>
                {sel.params.map((p) => (
                  <div key={p.name} style={{ minWidth: 170 }}>
                    <Field label={p.label} error={fieldErr[p.name]}>
                      {p.type === "choice" ? (
                        <select value={params[p.name]} onChange={(e) => setParams({ ...params, [p.name]: e.target.value })}>
                          {p.options.map((o) => <option key={o}>{o}</option>)}
                        </select>
                      ) : (
                        <input type={p.type === "int" ? "number" : "text"} min={p.min ?? undefined} max={p.max ?? undefined}
                          value={params[p.name]} onChange={(e) => setParams({ ...params, [p.name]: e.target.value })} />
                      )}
                    </Field>
                  </div>
                ))}
                <button className="btn" disabled={busy}>{busy ? "Running…" : "Run report"}</button>
                {res && <button type="button" className="btn secondary" onClick={csv}>Export CSV</button>}
                {res && <button type="button" className="btn secondary" onClick={() => window.print()}>Print / PDF</button>}
              </form>
              {err && <div className="alert error" style={{ marginTop: 12 }}>{err}</div>}
            </div>
          )}
          {res && (
            <div className="card print-area">
              <div className="print-only print-header">
                <div className="brand" style={{ color: "#0f766e", padding: 0 }}><div className="brand-mark">✚</div>MediTrace</div>
              </div>
              <h2 style={{ marginBottom: 4 }}>{res.title}</h2>
              <div className="muted small">
                {res.store} · generated {res.generated_at.replace("T", " ")} by {res.generated_by} · scope: {res.scope} · {res.row_count} row{res.row_count === 1 ? "" : "s"}
                {Object.keys(res.params).length > 0 && <> · parameters: {Object.entries(res.params).map(([k, v]) => `${k} = ${v}`).join(", ")}</>}
              </div>
              <div className="table-wrap report-table" style={{ marginTop: 12 }}>
                {res.rows.length === 0 ? <div className="empty">No rows match these parameters.</div> : (
                  <table>
                    <thead><tr>{res.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                    <tbody>{res.rows.map((row, i) => <tr key={i}>{res.columns.map((c) => <td key={c} className={typeof row[c] === "number" ? "num" : ""}>{fmtCell(row[c])}</td>)}</tr>)}</tbody>
                  </table>
                )}
              </div>
              <div style={{ marginTop: 10 }}>
                <button className="btn secondary sm no-print" onClick={() => setShowQuery(!showQuery)}>{showQuery ? "Hide" : "Show"} {res.store === "MySQL" ? "SQL" : "MongoDB pipeline"}</button>
                {(showQuery) && <pre className="mono query-box">{res.query}</pre>}
              </div>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
