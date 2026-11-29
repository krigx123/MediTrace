import { useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtDate, num, short } from "../api";
import { useAuth } from "../auth";
import { DaysLeft, Field, Loading, Status, Table, rules, useApi, useForm, useToast } from "../components/ui";

const today = () => new Date().toISOString().slice(0, 10);

export default function Batches() {
  const { user } = useAuth();
  const toast = useToast();
  const batches = useApi("/batches");
  const meds = useApi(user.org_type === "MANUFACTURER" ? "/medicines?mine=1" : null);
  const [created, setCreated] = useState(null);
  const canRegister = user.org_type === "MANUFACTURER" && user.verification_status === "VERIFIED";
  const f = useForm({ medicine_id: "", batch_no: "", mfg_date: today(), expiry_date: "", quantity_produced: "" }, {
    medicine_id: rules.required("Choose a medicine"),
    batch_no: (v) => (!/^[A-Za-z0-9-]{4,40}$/.test(v || "") ? "4-40 characters: letters, digits and '-'" : null),
    mfg_date: (v) => (!v ? "Required" : v > today() ? "Cannot be in the future" : null),
    expiry_date: (v, all) => (!v ? "Required" : v <= all.mfg_date ? "Must be after manufacturing date" : v <= today() ? "Already expired" : null),
    quantity_produced: rules.positiveInt,
  });
  const recall = async (b) => {
    if (!window.confirm(`Recall batch ${b.batch_no}? It will be blocked from transfer, sale and donation.`)) return;
    await api(`/batches/${b.batch_no}/recall`, { method: "POST" }); toast(`${b.batch_no} recalled`); batches.reload();
  };
  return (
    <>
      <h1>Batches</h1>
      <p className="muted">Registering a batch stores its SHA-256 fingerprint on the blockchain. Duplicate batch numbers are rejected by both MySQL and the smart contract.</p>
      <div className="grid" style={{ gridTemplateColumns: canRegister ? "minmax(0,2fr) minmax(0,1fr)" : "1fr" }}>
        <div className="card">
          <Loading state={batches}>
            <Table rows={batches.data} columns={[
              { label: "Batch", render: (b) => <Link to={`/batch/${b.batch_no}`}><b>{b.batch_no}</b></Link> },
              { label: "Medicine", render: (b) => <>{b.brand_name}<div className="muted small">{b.manufacturer}</div></> },
              { label: "Expiry", render: (b) => <>{fmtDate(b.expiry_date)}<div><DaysLeft days={b.days_to_expiry} /></div></> },
              { label: "Produced", render: (b) => num(b.quantity_produced) },
              { label: "Status", render: (b) => <Status value={b.expiry_status} /> },
              { label: "Registration tx", render: (b) => <span className="mono">{short(b.reg_tx_hash)}</span> },
              { label: "", render: (b) => (
                <div className="row">
                  <a className="btn secondary sm" href={`/api/batches/${b.batch_no}/qr.png`} target="_blank" rel="noreferrer">QR</a>
                  {user.role === "INSPECTOR" && b.status !== "RECALLED" && <button className="btn danger sm" onClick={() => recall(b)}>Recall</button>}
                </div>) },
            ]} />
          </Loading>
        </div>
        {canRegister && (
          <div className="card">
            <h2>Register a batch</h2>
            {f.errors._form && <div className="alert error">{f.errors._form}</div>}
            {created && <div className="alert success">Batch <b>{created.batch_no}</b> registered.<br />Tx: <span className="mono hash">{created.reg_tx_hash}</span>
              <div style={{ marginTop: 8 }}><img alt="QR" width="140" src={`/api/batches/${created.batch_no}/qr.png`} /></div></div>}
            <form className="form" noValidate onSubmit={f.submit(async (v) => {
              const r = await api("/batches", { method: "POST", body: v });
              setCreated(r); toast("Batch registered on-chain"); f.setValues({ ...v, batch_no: "", quantity_produced: "" }); batches.reload();
            })}>
              <Field label="Medicine" error={f.errors.medicine_id}>
                <select value={f.values.medicine_id} onChange={f.set("medicine_id")}>
                  <option value="">Select…</option>
                  {(meds.data || []).map((m) => <option key={m.medicine_id} value={m.medicine_id}>{m.brand_name} ({m.generic_name} {m.strength})</option>)}
                </select>
              </Field>
              <Field label="Batch number" error={f.errors.batch_no}><input value={f.values.batch_no} onChange={f.set("batch_no")} placeholder="SP-PCM-2604" style={{ textTransform: "uppercase" }} /></Field>
              <div className="form-row">
                <Field label="Manufactured" error={f.errors.mfg_date}><input type="date" max={today()} value={f.values.mfg_date} onChange={f.set("mfg_date")} /></Field>
                <Field label="Expires" error={f.errors.expiry_date}><input type="date" min={today()} value={f.values.expiry_date} onChange={f.set("expiry_date")} /></Field>
              </div>
              <Field label="Quantity produced (units)" error={f.errors.quantity_produced}><input type="number" min="1" value={f.values.quantity_produced} onChange={f.set("quantity_produced")} /></Field>
              <button className="btn" disabled={f.busy}>{f.busy ? "Writing to blockchain…" : "Register on blockchain"}</button>
            </form>
          </div>
        )}
      </div>
    </>
  );
}
