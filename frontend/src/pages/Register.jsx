import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { Field, rules, useForm } from "../components/ui";

const R = {
  org_name: (v) => (!v || v.trim().length < 3 ? "At least 3 characters" : null),
  org_type: rules.required("Choose a type"),
  licence_no: (v) => (!/^[A-Za-z0-9/-]{5,40}$/.test(v || "") ? "5-40 characters: letters, digits, '/' or '-'" : null),
  city: rules.required(), state: rules.required(),
  contact_email: rules.email,
  latitude: (v) => (v === "" || isNaN(v) || v < -90 || v > 90 ? "Latitude between -90 and 90" : null),
  longitude: (v) => (v === "" || isNaN(v) || v < -180 || v > 180 ? "Longitude between -180 and 180" : null),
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
  const [done, setDone] = useState(null);
  const f = useForm({ org_name: "", org_type: "", licence_no: "", address: "", city: "Bengaluru", state: "Karnataka", contact_email: "",
    latitude: "12.9716", longitude: "77.5946", username: "", email: "", password: "", confirm: "" }, R);
  const useMyLocation = () => navigator.geolocation?.getCurrentPosition((p) =>
    f.setValues((v) => ({ ...v, latitude: p.coords.latitude.toFixed(6), longitude: p.coords.longitude.toFixed(6) })));
  const F = (k, label, props = {}) => (
    <Field label={label} error={f.errors[k]}><input value={f.values[k]} onChange={f.set(k)} {...props} /></Field>
  );
  return (
    <div style={{ maxWidth: 820, margin: "30px auto", padding: 16 }}>
      <div className="brand" style={{ color: "var(--primary)" }}><div className="brand-mark">✚</div>MediTrace</div>
      <div className="card">
        <h2>Register your organisation</h2>
        <p className="muted">Your licence number is verified by a regulatory inspector before your organisation can transact. A custody wallet is assigned automatically.</p>
        {done ? (
          <div className="alert success">{done.message}<br />Custody wallet: <span className="mono">{done.wallet}</span><br /><Link to="/login">Go to sign in →</Link></div>
        ) : (
          <form className="form" noValidate onSubmit={f.submit(async (v) => setDone(await api("/auth/register", { method: "POST", body: v })))}>
            {f.errors._form && <div className="alert error">{f.errors._form}</div>}
            <h3>Organisation</h3>
            <div className="form-row">
              {F("org_name", "Organisation name")}
              <Field label="Type" error={f.errors.org_type}>
                <select value={f.values.org_type} onChange={f.set("org_type")}>
                  <option value="">Select…</option><option value="MANUFACTURER">Manufacturer</option><option value="DISTRIBUTOR">Distributor</option>
                  <option value="PHARMACY">Pharmacy</option><option value="NGO_CLINIC">NGO / Charitable clinic</option>
                </select>
              </Field>
              {F("licence_no", "Drug licence / registration no.", { placeholder: "KA-RET-2026-0001" })}
            </div>
            <div className="form-row">{F("address", "Address")}{F("city", "City")}{F("state", "State")}{F("contact_email", "Contact e-mail", { type: "email" })}</div>
            <div className="form-row">
              {F("latitude", "Latitude", { inputMode: "decimal" })}{F("longitude", "Longitude", { inputMode: "decimal" })}
              <div style={{ alignSelf: "end" }}><button type="button" className="btn secondary" onClick={useMyLocation}>Use my location</button></div>
            </div>
            <h3>Administrator account</h3>
            <div className="form-row">
              {F("username", "Username", { autoComplete: "username" })}{F("email", "E-mail", { type: "email" })}
              <div>{F("password", "Password", { type: "password", autoComplete: "new-password" })}<PasswordMeter value={f.values.password} /></div>
              {F("confirm", "Confirm password", { type: "password" })}
            </div>
            <div className="row"><button className="btn" disabled={f.busy}>{f.busy ? "Submitting…" : "Register"}</button><Link to="/login">Back to sign in</Link></div>
          </form>
        )}
      </div>
    </div>
  );
}
