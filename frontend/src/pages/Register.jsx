import { Link, useNavigate } from "react-router-dom";
import { api, setToken } from "../api";
import { useAuth } from "../auth";
import { Field, rules, useForm } from "../components/ui";

const R = {
  org_name: (v) => (!v || v.trim().length < 3 ? "At least 3 characters" : null),
  org_type: rules.required("Choose a type"),
  city: (v) => (!v || v.trim().length < 2 ? "Enter your city" : null),
  username: (v) => (!/^[A-Za-z0-9_.]{3,40}$/.test(v || "") ? "3-40 letters, digits, '_' or '.'" : null),
  email: rules.email,
  password: (v) => (!v || v.length < 8 || !/[A-Za-z]/.test(v) || !/\d/.test(v) ? "8+ characters with letters and digits" : null),
  confirm: (v, all) => (v !== all.password ? "Passwords do not match" : null),
};

export function passwordScore(pw) {
  let s = 0;
  if (pw.length >= 8) s++;
  if (pw.length >= 12) s++;
  if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) s++;
  if (/\d/.test(pw)) s++;
  if (/[^A-Za-z0-9]/.test(pw)) s++;
  return Math.min(s, 4);
}
const LEVELS = [["Too weak", "#d92d20"], ["Weak", "#f79009"], ["Fair", "#fdb022"], ["Good", "#12a150"], ["Strong", "#067647"]];

function PasswordMeter({ value }) {
  if (!value) return null;
  const sc = passwordScore(value);
  return (
    <div aria-live="polite">
      <div className="pw-meter"><div style={{ width: `${(sc + 1) * 20}%`, background: LEVELS[sc][1] }} /></div>
      <span className="small" style={{ color: LEVELS[sc][1] }}>{LEVELS[sc][0]}</span>
    </div>
  );
}

export default function Register() {
  const nav = useNavigate();
  const { refresh } = useAuth();
  const f = useForm({ org_name: "", org_type: "", city: "", username: "", email: "", password: "", confirm: "" }, R);
  const F = (k, label, props = {}) => (
    <Field label={label} error={f.errors[k]}><input value={f.values[k]} onChange={f.set(k)} {...props} /></Field>
  );
  const submit = f.submit(async (v) => {
    const r = await api("/auth/register", { method: "POST", body: v });
    setToken(r.token);
    await refresh();
    nav("/verification?new=1");
  });
  return (
    <div style={{ maxWidth: 560, margin: "30px auto", padding: 16 }}>
      <div className="brand" style={{ color: "var(--primary)" }}><div className="brand-mark">✚</div>MediTrace</div>
      <div className="card">
        <Steps current={1} />
        <h2>Create your organisation account</h2>
        <p className="muted">Just the basics to get started. You'll add your licence, address and location on the next screen, and an inspector verifies them before you can transact.</p>
        <form className="form" noValidate onSubmit={submit}>
          {f.errors._form && <div className="alert error">{f.errors._form}</div>}
          {F("org_name", "Organisation name", { placeholder: "e.g. GreenLeaf Pharmacy", autoFocus: true })}
          <div className="form-row">
            <Field label="Type" error={f.errors.org_type}>
              <select value={f.values.org_type} onChange={f.set("org_type")}>
                <option value="">Select…</option><option value="MANUFACTURER">Manufacturer</option><option value="DISTRIBUTOR">Distributor</option>
                <option value="PHARMACY">Pharmacy / chemist</option><option value="NGO_CLINIC">NGO / charitable clinic</option>
              </select>
            </Field>
            {F("city", "City", { placeholder: "Bengaluru" })}
          </div>
          <div className="form-row">
            {F("username", "Username", { autoComplete: "username" })}
            {F("email", "E-mail", { type: "email", autoComplete: "email" })}
          </div>
          <div className="form-row">
            <div>{F("password", "Password", { type: "password", autoComplete: "new-password" })}<PasswordMeter value={f.values.password} /></div>
            {F("confirm", "Confirm password", { type: "password", autoComplete: "new-password" })}
          </div>
          <div className="row"><button className="btn" disabled={f.busy}>{f.busy ? "Creating…" : "Create account →"}</button><Link to="/login">I already have an account</Link></div>
        </form>
      </div>
    </div>
  );
}

export function Steps({ current, status }) {
  const steps = ["Create account", "Verification details", "Inspector review"];
  return (
    <ol className="steps">
      {steps.map((s, i) => {
        const n = i + 1;
        const state = n < current ? "done" : n === current ? (status === "REJECTED" ? "bad" : "now") : "todo";
        return <li key={s} className={`step ${state}`}><span className="step-n">{state === "done" ? "✓" : state === "bad" ? "!" : n}</span>{s}</li>;
      })}
    </ol>
  );
}
