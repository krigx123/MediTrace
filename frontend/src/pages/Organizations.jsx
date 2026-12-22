import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, fmtDate, fmtDateTime } from "../api";
import { ORGS_CHANGED, urgency, waitingLabel } from "../components/ReviewBell";
import { Loading, Status, useApi, useToast } from "../components/ui";

const TABS = [
  { key: "review", label: "Waiting for review", test: (o) => o.priority === 1, tone: "info" },
  { key: "incomplete", label: "Details missing", test: (o) => o.priority === 2, tone: "warn" },
  { key: "rejected", label: "Rejected", test: (o) => o.priority === 3, tone: "danger" },
  { key: "verified", label: "Verified", test: (o) => o.priority === 4, tone: "ok" },
  { key: "all", label: "All", test: () => true, tone: "" },
];
const TYPES = { MANUFACTURER: "Manufacturer", DISTRIBUTOR: "Distributor", PHARMACY: "Pharmacy", NGO_CLINIC: "NGO / clinic" };

export default function Organizations() {
  const toast = useToast();
  const o = useApi("/orgs");
  const [params, setParams] = useSearchParams();
  const tab = params.get("status") || "all";
  const focus = +params.get("focus") || null;
  const [type, setType] = useState("");
  const [q, setQ] = useState("");
  const [rejecting, setRejecting] = useState(null);

  const rows = o.data || [];
  const counts = useMemo(() => Object.fromEntries(TABS.map((t) => [t.key, rows.filter(t.test).length])), [rows]);
  const shown = useMemo(() => {
    const t = TABS.find((x) => x.key === tab) || TABS[4];
    const needle = q.trim().toLowerCase();
    return rows.filter((r) => t.test(r) && (!type || r.org_type === type)
      && (!needle || `${r.org_name} ${r.licence_no || ""} ${r.city || ""} ${r.contact_email || ""}`.toLowerCase().includes(needle)));
  }, [rows, tab, type, q]);

  useEffect(() => {
    if (focus && o.data) setTimeout(() => document.getElementById(`org-${focus}`)?.scrollIntoView({ behavior: "smooth", block: "center" }), 100);
  }, [focus, o.data]);

  const decide = async (org, status, note) => {
    await api(`/orgs/${org.org_id}/verification`, { method: "POST", body: { status, note } });
    toast(`${org.org_name}: ${status.toLowerCase()}`);
    setRejecting(null);
    o.reload();
    window.dispatchEvent(new Event(ORGS_CHANGED));
  };
  const setTab = (k) => { const p = new URLSearchParams(params); p.set("status", k); p.delete("focus"); setParams(p); };

  return (
    <>
      <h1>Organisations</h1>
      <p className="muted">New organisations sign up with basic details, then submit their licence, address and location. They join the review queue at the top, <b>oldest request first</b>; anything waiting over a day is highlighted.</p>

      <div className="queue-tabs">
        {TABS.map((t) => (
          <button key={t.key} className={`queue-tab ${tab === t.key ? "on" : ""} ${t.tone}`} onClick={() => setTab(t.key)}>
            <span className="queue-n">{counts[t.key] ?? "–"}</span>{t.label}
          </button>
        ))}
      </div>

      <div className="card">
        <div className="filter-bar">
          <input placeholder="Search name, licence, city or e-mail…" value={q} onChange={(e) => setQ(e.target.value)} />
          <select value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">All types</option>
            {Object.entries(TYPES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <span className="small muted">{shown.length} shown</span>
        </div>
        <Loading state={o}>
          {shown.length === 0 ? <div className="muted">Nothing here{tab === "review" ? ": the review queue is empty." : "."}</div> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Priority</th><th>Organisation</th><th>Type</th><th>Licence</th><th>Address</th><th>Submitted</th><th>Status</th><th /></tr></thead>
                <tbody>
                  {shown.map((x) => (
                    <tr key={x.org_id} id={`org-${x.org_id}`} className={`${x.priority === 1 ? "row-review" : ""} ${focus === x.org_id ? "row-focus" : ""}`}>
                      <td>
                        {x.priority === 1
                          ? <span className={`prio b-${urgency(x.waiting_hours)}`} title="Position in the review queue">#{x.queue_position}<small>{waitingLabel(x.waiting_hours)}</small></span>
                          : x.priority === 2 ? <span className="small muted">waiting for org</span> : <span className="small muted">—</span>}
                      </td>
                      <td><b>{x.org_name}</b><div className="muted small">{x.contact_email}</div></td>
                      <td className="small">{TYPES[x.org_type]}</td>
                      <td>{x.licence_no ? <span className="mono small">{x.licence_no}</span> : <span className="badge b-warn">not submitted</span>}</td>
                      <td className="small">
                        {[x.address, x.city, x.state].filter(Boolean).join(", ") || "—"}
                        {x.latitude != null && <div><a className="small" target="_blank" rel="noreferrer" href={`https://www.openstreetmap.org/?mlat=${x.latitude}&mlon=${x.longitude}#map=17/${x.latitude}/${x.longitude}`}>View location ↗</a></div>}
                      </td>
                      <td className="small">{x.details_submitted_at ? fmtDateTime(x.details_submitted_at) : <span className="muted">signed up {fmtDate(x.created_at)}</span>}</td>
                      <td>
                        <Status value={x.verification_status} />
                        {x.review_note && <div className="small muted" style={{ maxWidth: 220 }}>“{x.review_note}”</div>}
                        {x.reviewed_at && <div className="small muted">{fmtDate(x.reviewed_at)}</div>}
                      </td>
                      <td>
                        {rejecting === x.org_id
                          ? <RejectBox onCancel={() => setRejecting(null)} onReject={(note) => decide(x, "REJECTED", note)} />
                          : (
                            <div className="row" style={{ flexWrap: "nowrap" }}>
                              {x.verification_status !== "VERIFIED" && <button className="btn sm" disabled={!x.details_complete} title={x.details_complete ? "" : "Waiting for licence, address and location"} onClick={() => decide(x, "VERIFIED")}>Verify</button>}
                              {x.verification_status !== "REJECTED" && <button className="btn secondary sm" onClick={() => setRejecting(x.org_id)}>Reject</button>}
                            </div>
                          )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Loading>
      </div>
    </>
  );
}

function RejectBox({ onCancel, onReject }) {
  const [note, setNote] = useState("");
  return (
    <div className="reject-box">
      <input autoFocus placeholder="Reason (shown to the organisation)" value={note} onChange={(e) => setNote(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && note.trim()) onReject(note.trim()); if (e.key === "Escape") onCancel(); }} />
      <div className="row" style={{ flexWrap: "nowrap" }}>
        <button className="btn danger sm" disabled={!note.trim()} onClick={() => onReject(note.trim())}>Reject</button>
        <button className="btn secondary sm" onClick={onCancel}>Cancel</button>
      </div>
    </div>
  );
}
