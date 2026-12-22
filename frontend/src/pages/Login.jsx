import { useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { Field, rules, useForm } from "../components/ui";


export default function Login() {
  const { user, login } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const f = useForm({ username: "", password: "" }, { username: rules.required("Enter your username"), password: rules.required("Enter your password") });
  const [show, setShow] = useState(false);
  const [demo, setDemo] = useState(null);
  useEffect(() => { api("/public-config").then(setDemo).catch(() => setDemo(null)); }, []);
  if (user) return <Navigate to={loc.state?.from || "/dashboard"} replace />;
  return (
    <div className="auth-page">
      <section className="auth-hero">
        <div className="brand" style={{ padding: 0 }}><div className="brand-mark">✚</div>MediTrace</div>
        <h1>Medicine provenance and redistribution, verified on the blockchain.</h1>
        <ul>
          <li>Every batch fingerprinted with SHA-256 and registered on Ethereum.</li>
          <li>Custody tracked from manufacturer to pharmacy, with tamper detection at every scan.</li>
          <li>Near-expiry stock flagged automatically and matched to the nearest NGO or clinic.</li>
        </ul>
        <div><Link to="/verify" className="btn secondary">Verify a medicine without logging in →</Link></div>
      </section>
      <section className="auth-form">
        <div className="card">
          <h2>Sign in</h2>
          {f.errors._form && <div className="alert error">{f.errors._form}</div>}
          <form className="form" onSubmit={f.submit(async (v) => { await login(v.username.trim(), v.password); nav(loc.state?.from || "/dashboard"); })} noValidate>
            <Field label="Username or e-mail" error={f.errors.username}>
              <input value={f.values.username} onChange={f.set("username")} autoComplete="username" autoFocus />
            </Field>
            <Field label="Password" error={f.errors.password}>
              <div className="row" style={{ flexWrap: "nowrap" }}>
                <input type={show ? "text" : "password"} value={f.values.password} onChange={f.set("password")} autoComplete="current-password" />
                <button type="button" className="btn secondary sm" onClick={() => setShow(!show)}>{show ? "Hide" : "Show"}</button>
              </div>
            </Field>
            <button className="btn" disabled={f.busy}>{f.busy ? "Signing in…" : "Sign in"}</button>
          </form>
          <p className="muted small">New organisation? <Link to="/register">Register for licence verification</Link></p>
          {demo?.demo_accounts?.length > 0 && (
            <div className="alert info small" style={{ marginTop: 12 }}>
              Demo accounts (password <b>{demo.demo_password}</b>):<br />
              {demo.demo_accounts.map((d) => (
                <button key={d} type="button" className="btn secondary sm" style={{ margin: "4px 4px 0 0" }}
                  onClick={() => f.setValues({ username: d, password: demo.demo_password })}>{d}</button>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
