import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../api";

export function Badge({ children, tone }) {
  return <span className={`badge ${tone ? "b-" + tone : ""}`}>{children}</span>;
}

const TONES = {
  GENUINE: "ok", VERIFIED: "ok", CONFIRMED: "ok", DELIVERED: "ok", VALID: "ok", ACTIVE: "ok", RESOLVED: "ok", CLOSED: "",
  TAMPERED: "danger", TAMPERING: "danger", REJECTED: "danger", EXPIRED: "danger", RECALLED: "danger", FAILED: "danger",
  DUPLICATE: "warn", NEAR_EXPIRY: "warn", PENDING: "warn", OPEN: "info", MATCHED: "info", IN_TRANSIT: "info",
  PARTIAL: "info", LISTED: "info", ACKNOWLEDGED: "", UNKNOWN: "", INVESTIGATING: "warn", FALSE_POSITIVE: "",
};
export function Status({ value }) {
  return <Badge tone={TONES[value]}>{String(value ?? "—").replace(/_/g, " ")}</Badge>;
}

export function DaysLeft({ days }) {
  if (days == null) return "—";
  const tone = days < 0 ? "danger" : days <= 30 ? "danger" : days <= 90 ? "warn" : "ok";
  return <Badge tone={tone}>{days < 0 ? `expired ${-days}d ago` : `${days} days`}</Badge>;
}

export function Field({ label, error, children, hint }) {
  return (
    <label className={`field ${error ? "invalid" : ""}`}>
      {label}
      {children}
      {error ? <span className="err">{error}</span> : hint ? <span className="muted small">{hint}</span> : null}
    </label>
  );
}

export function Table({ columns, rows, empty = "Nothing to show yet." }) {
  if (!rows || rows.length === 0) return <div className="empty">{empty}</div>;
  return (
    <div className="table-wrap">
      <table>
        <thead><tr>{columns.map((c) => <th key={c.key || c.label}>{c.label}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.id ?? i}>{columns.map((c) => <td key={c.key || c.label}>{c.render ? c.render(r) : r[c.key]}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function useApi(path, deps = []) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const reload = useCallback(() => {
    if (!path) return;
    setLoading(true);
    api(path).then((d) => { setData(d); setError(null); }).catch(setError).finally(() => setLoading(false));
  }, [path]);
  useEffect(() => { reload(); }, [reload, ...deps]);
  return { data, error, loading, reload };
}

export function Loading({ state, children }) {
  if (state.loading && !state.data) return <div className="empty">Loading…</div>;
  if (state.error) return <div className="alert error">{state.error.message}</div>;
  return children;
}

const ToastCtx = createContext(() => {});
export function ToastProvider({ children }) {
  const [toast, setToast] = useState(null);
  const show = useCallback((message, kind = "success") => {
    setToast({ message, kind });
    setTimeout(() => setToast(null), 4500);
  }, []);
  return (
    <ToastCtx.Provider value={show}>
      {children}
      {toast && <div className={`alert ${toast.kind} toast`}>{toast.message}</div>}
    </ToastCtx.Provider>
  );
}
export const useToast = () => useContext(ToastCtx);

// Form state helper with client-side validation rules and server field errors.
export function useForm(initial, rules = {}) {
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setValues((v) => ({ ...v, [k]: e.target.type === "number" ? e.target.value : e.target.value }));
  const validate = () => {
    const errs = {};
    for (const [k, rule] of Object.entries(rules)) {
      const msg = rule(values[k], values);
      if (msg) errs[k] = msg;
    }
    setErrors(errs);
    return Object.keys(errs).length === 0;
  };
  const submit = (fn) => async (e) => {
    e && e.preventDefault();
    if (!validate()) return;
    setBusy(true);
    try { await fn(values); } catch (err) { setErrors({ ...(err.fields || {}), _form: err.message }); } finally { setBusy(false); }
  };
  return { values, setValues, errors, setErrors, busy, set, submit };
}

export const rules = {
  required: (msg = "Required") => (v) => (v === undefined || v === null || String(v).trim() === "" ? msg : null),
  positiveInt: (v) => (!/^\d+$/.test(String(v ?? "")) || Number(v) < 1 ? "Enter a whole number ≥ 1" : null),
  email: (v) => (!/^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/.test(v || "") ? "Enter a valid e-mail" : null),
};
