import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";

const SEEN_KEY = "meditrace_orgs_seen_at";
export const ORGS_CHANGED = "meditrace-orgs-changed";

export const waitingLabel = (h) => (h == null ? "" : h < 1 ? "just now" : h < 24 ? `${h} h` : `${Math.floor(h / 24)} d ${h % 24} h`);
export const urgency = (h) => (h >= 48 ? "danger" : h >= 24 ? "warn" : "info");

// Polls the inspector's review queue. Shared by the bell and the sidebar badge.
export function useReviewSummary(enabled) {
  const [sum, setSum] = useState(null);
  const load = useCallback(async () => {
    if (!enabled) return;
    try { setSum(await api("/orgs/review-summary")); } catch { /* keep the last value */ }
  }, [enabled]);
  useEffect(() => {
    if (!enabled) return undefined;
    load();
    const t = setInterval(load, 30000);
    window.addEventListener(ORGS_CHANGED, load);
    window.addEventListener("focus", load);
    return () => { clearInterval(t); window.removeEventListener(ORGS_CHANGED, load); window.removeEventListener("focus", load); };
  }, [enabled, load]);
  return sum;
}

export default function ReviewBell({ sum }) {
  const [open, setOpen] = useState(false);
  const [seen, setSeen] = useState(() => localStorage.getItem(SEEN_KEY) || "");
  const [toast, setToast] = useState(null);
  const prevIds = useRef(null);
  const box = useRef(null);

  const waiting = sum?.waiting || [];
  const isNew = (w) => !seen || (w.details_submitted_at && new Date(w.details_submitted_at) > new Date(seen));
  const unread = waiting.filter(isNew).length;

  // Pop a toast when a new organisation joins the queue while the inspector is signed in
  useEffect(() => {
    if (!sum) return;   // nothing loaded yet: the first answer sets the baseline, it is not "new"
    const ids = new Set(waiting.map((w) => w.org_id));
    if (prevIds.current) {
      const fresh = waiting.filter((w) => !prevIds.current.has(w.org_id));
      if (fresh.length) { setToast(fresh[fresh.length - 1]); setTimeout(() => setToast(null), 8000); }
    }
    prevIds.current = ids;
  }, [sum]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const close = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const markSeen = () => {
    const at = sum?.latest_submitted_at || new Date().toISOString();
    localStorage.setItem(SEEN_KEY, at); setSeen(at);
  };

  return (
    <div className="bell-wrap" ref={box}>
      <button className={`bell ${unread ? "ring" : ""}`} onClick={() => setOpen((o) => !o)} aria-label={`${waiting.length} organisations waiting for verification`}>
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9" /><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
        </svg>
        {waiting.length > 0 && <span className={`bell-count ${unread ? "new" : ""}`}>{unread || waiting.length}</span>}
      </button>
      {open && (
        <div className="bell-menu">
          <div className="bell-head">
            <b>Verification requests</b>
            {unread > 0 && <button className="linklike small" onClick={markSeen}>Mark all as seen</button>}
          </div>
          {waiting.length === 0 && <div className="muted small" style={{ padding: 12 }}>No organisations are waiting for review.</div>}
          {waiting.map((w, i) => (
            <Link key={w.org_id} to={`/organizations?status=review&focus=${w.org_id}`} className="bell-item" onClick={() => setOpen(false)}>
              <span className={`bell-rank b-${urgency(w.waiting_hours)}`}>#{i + 1}</span>
              <span className="bell-main">
                <b>{w.org_name}</b>
                <span className="small muted">{w.org_type.replace("_", " / ").toLowerCase()} · {w.city} · waiting {waitingLabel(w.waiting_hours)}</span>
              </span>
              {isNew(w) && <span className="badge b-info">NEW</span>}
            </Link>
          ))}
          {sum?.incomplete > 0 && <div className="small muted bell-foot">{sum.incomplete} more signed up but haven't submitted licence details yet.</div>}
          <Link to="/organizations?status=review" className="bell-all" onClick={() => { setOpen(false); markSeen(); }}>Open review queue →</Link>
        </div>
      )}
      {toast && (
        <Link to={`/organizations?status=review&focus=${toast.org_id}`} className="alert info toast bell-toast" onClick={() => setToast(null)}>
          🔔 New verification request: <b>{toast.org_name}</b> ({toast.org_type.replace("_", " / ").toLowerCase()}, {toast.city}). Review →
        </Link>
      )}
    </div>
  );
}
