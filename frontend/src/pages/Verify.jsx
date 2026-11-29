import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, fmtDate, fmtDateTime, num } from "../api";
import { useAuth } from "../auth";
import { DaysLeft, Table } from "../components/ui";

const VERDICT = {
  GENUINE: ["✔", "Genuine batch", "The record matches the fingerprint on the blockchain."],
  TAMPERED: ["✖", "Tampering detected", "The database record does not match the blockchain."],
  DUPLICATE: ["!", "Possible duplicate / cloned label", "The code is real but this pack should not be with you."],
  UNKNOWN: ["?", "Unknown batch", "This code was never registered by any manufacturer."],
};

function Scanner({ onCode }) {
  const ref = useRef(null);
  const [err, setErr] = useState(null);
  useEffect(() => {
    let scanner;
    import("html5-qrcode").then(({ Html5Qrcode }) => {
      scanner = new Html5Qrcode("qr-reader");
      ref.current = scanner;
      scanner.start({ facingMode: "environment" }, { fps: 10, qrbox: 220 }, (text) => { onCode(text); scanner.stop().catch(() => {}); }, () => {})
        .catch((e) => setErr("Camera unavailable: " + e));
    });
    return () => { ref.current?.stop?.().catch(() => {}); };
  }, [onCode]);
  return <>{err && <div className="alert warn">{err}</div>}<div id="qr-reader" /></>;
}

export default function Verify() {
  const { code: routeCode } = useParams();
  const { user } = useAuth();
  const [code, setCode] = useState(routeCode || "");
  const [res, setRes] = useState(null);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const [camera, setCamera] = useState(false);
  const run = async (c, channel = "manual") => {
    if (!c.trim()) { setErr("Enter or scan a batch code"); return; }
    setBusy(true); setErr(null);
    try { setRes(await api("/verify", { method: "POST", body: { code: c, channel } })); } catch (e) { setErr(e.message); setRes(null); } finally { setBusy(false); }
  };
  useEffect(() => { if (routeCode) run(routeCode, "link"); }, [routeCode]); // eslint-disable-line
  const v = res && VERDICT[res.result];
  return (
    <>
      <div className="row">{!user && <div className="brand" style={{ color: "var(--primary)", padding: 0 }}><div className="brand-mark">✚</div>MediTrace</div>}<span className="spacer" />{!user && <Link to="/login">Sign in</Link>}</div>
      <h1>Verify a medicine batch</h1>
      <p className="muted">Scan the QR code on the pack or type the batch number. The record is re-hashed and compared with the blockchain; every scan is logged.</p>
      <div className="grid g2">
        <div className="card">
          <form className="row" onSubmit={(e) => { e.preventDefault(); run(code); }}>
            <input style={{ flex: 1, minWidth: 180 }} value={code} onChange={(e) => setCode(e.target.value)} placeholder="e.g. SP-PCM-2601" aria-label="Batch code" />
            <button className="btn" disabled={busy}>{busy ? "Checking…" : "Verify"}</button>
            <button type="button" className="btn secondary" onClick={() => setCamera(!camera)}>{camera ? "Close camera" : "Scan QR"}</button>
          </form>
          {camera && <div style={{ marginTop: 12 }}><Scanner onCode={(t) => { setCamera(false); setCode(t); run(t, "qr"); }} /></div>}
          {err && <div className="alert error" style={{ marginTop: 12 }}>{err}</div>}
          <p className="muted small">Try: SP-PCM-2601 (genuine), SP-PCM-2603 (tampered in the database), FAKE-PCM-0001 (unknown).</p>
        </div>
        {res && (
          <div className={`verdict v-${res.result}`}>
            <div className="icon">{v[0]}</div>
            <div><h2>{v[1]}</h2><div>{v[2]}</div>{res.reasons.map((r) => <div key={r} className="small" style={{ marginTop: 6 }}>{r}</div>)}
              {res.alert_id && <div className="small" style={{ marginTop: 6 }}>Counterfeit alert #{res.alert_id} raised for the regulator.</div>}</div>
          </div>
        )}
      </div>
      {res?.warnings && <div className="alert error" style={{ marginTop: 16 }}>{res.warnings.join(" ")}</div>}
      {res?.batch && (
        <div className="grid g2" style={{ marginTop: 16 }}>
          <div className="card">
            <h3>{res.batch.brand_name} <span className="muted">({res.batch.generic_name} {res.batch.strength})</span></h3>
            <table><tbody>
              <tr><th>Batch</th><td><Link to={`/batch/${res.batch.batch_no}`}>{res.batch.batch_no}</Link></td></tr>
              <tr><th>Manufacturer</th><td>{res.batch.manufacturer}</td></tr>
              <tr><th>Expiry</th><td>{fmtDate(res.batch.expiry_date)} <DaysLeft days={res.days_to_expiry} /></td></tr>
              <tr><th>Hash recomputed from DB</th><td className="mono hash">{res.recomputed_hash}</td></tr>
              <tr><th>Hash on blockchain</th><td className="mono hash">{res.chain_hash}</td></tr>
            </tbody></table>
          </div>
          <div className="card">
            <h3>Custody trail</h3>
            <ul className="timeline">
              <li><b>Registered by {res.batch.manufacturer}</b><div className="muted small">{num(res.batch.quantity_produced)} units</div></li>
              {res.timeline.map((t) => <li key={t.tx_hash}><b>{t.from_org} → {t.to_org}</b> · {num(t.quantity)}<div className="muted small">{fmtDateTime(t.transfer_time)}</div></li>)}
            </ul>
            <h3>Current holders</h3>
            <Table rows={res.holders} columns={[{ label: "Organisation", key: "org_name" }, { label: "Units", render: (h) => num(h.quantity_available) }]} />
          </div>
        </div>
      )}
    </>
  );
}
