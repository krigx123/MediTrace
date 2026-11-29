import { useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtDate, num } from "../api";
import { useAuth } from "../auth";
import { Badge, DaysLeft, Field, Loading, Table, rules, useApi, useForm, useToast } from "../components/ui";

export default function Inventory() {
  const { user } = useAuth();
  const toast = useToast();
  const stock = useApi("/stock");
  const orgs = useApi("/orgs");
  const [result, setResult] = useState(null);
  const inspector = user.role === "INSPECTOR";
  const canTransfer = ["MANUFACTURER", "DISTRIBUTOR", "PHARMACY"].includes(user.org_type) && user.verification_status === "VERIFIED";
  const f = useForm({ batch_no: "", to_org_id: "", quantity: "" }, {
    batch_no: rules.required("Choose a batch"), to_org_id: rules.required("Choose a receiver"),
    quantity: (v, all) => {
      const line = (stock.data || []).find((s) => s.batch_no === all.batch_no);
      if (rules.positiveInt(v)) return rules.positiveInt(v);
      return line && Number(v) > line.quantity_available ? `Only ${line.quantity_available} available` : null;
    },
  });
  const receivers = (orgs.data || []).filter((o) => o.org_id !== user.org_id && o.verification_status === "VERIFIED" && o.org_type !== "MANUFACTURER");
  const dispense = async (s) => {
    const q = window.prompt(`Units of ${s.brand_name} (${s.batch_no}) dispensed to patients:`, "10");
    if (!q) return;
    try { await api(`/stock/${s.stock_id}/dispense`, { method: "POST", body: { quantity: q } }); toast("Stock updated (audited)"); stock.reload(); }
    catch (e) { toast(e.message, "error"); }
  };
  const list = async (s) => {
    const free = s.quantity_available - s.listed_qty;
    const q = window.prompt(`Offer how many units of ${s.brand_name} (${s.batch_no}) for donation? (max ${free})`, String(free));
    if (!q) return;
    try { await api("/donations/listings", { method: "POST", body: { stock_id: s.stock_id, quantity_offered: q } }); toast("Listed for donation"); stock.reload(); }
    catch (e) { toast(e.message, "error"); }
  };
  return (
    <>
      <h1>{inspector ? "Network inventory" : "Inventory & custody transfer"}</h1>
      <p className="muted">Transfers are signed by your organisation's custody wallet. The smart contract and the stored procedure both check that you hold enough units.</p>
      <div className="grid" style={{ gridTemplateColumns: canTransfer ? "minmax(0,2fr) minmax(0,1fr)" : "1fr" }}>
        <div className="card">
          <Loading state={stock}>
            <Table rows={stock.data} empty="No stock held." columns={[
              { label: "Batch", render: (s) => <Link to={`/batch/${s.batch_no}`}><b>{s.batch_no}</b></Link> },
              { label: "Medicine", key: "brand_name" },
              ...(inspector ? [{ label: "Holder", key: "org_name" }] : []),
              { label: "Units", render: (s) => num(s.quantity_available) },
              { label: "Expiry", render: (s) => <>{fmtDate(s.expiry_date)} <DaysLeft days={s.days_to_expiry} /></> },
              ...(!inspector ? [{ label: "Donation", render: (s) => !s.donation_allowed ? <Badge tone="danger">Sched. {s.schedule_code}: blocked</Badge>
                : s.listed_qty > 0 ? <Badge tone="info">{s.listed_qty} listed</Badge> : s.days_to_expiry < s.min_shelf_life_days ? <Badge tone="danger">shelf life too short</Badge> : <Badge tone="ok">eligible</Badge> }] : []),
              ...(!inspector ? [{ label: "", render: (s) => (
                <div className="row">
                  {["PHARMACY", "NGO_CLINIC"].includes(user.org_type) && <button className="btn secondary sm" onClick={() => dispense(s)}>Dispense</button>}
                  {["PHARMACY", "DISTRIBUTOR"].includes(user.org_type) && s.donation_allowed && s.days_to_expiry >= s.min_shelf_life_days && s.days_to_expiry <= 120 && s.quantity_available > s.listed_qty &&
                    <button className="btn sm" onClick={() => list(s)}>List for donation</button>}
                </div>) }] : []),
            ]} />
          </Loading>
        </div>
        {canTransfer && (
          <div className="card">
            <h2>Transfer custody</h2>
            {f.errors._form && <div className="alert error">{f.errors._form}</div>}
            {result && <div className="alert success">Sent {num(result.quantity)} units of {result.batch_no} to {result.to_org}.<br /><span className="mono hash">{result.tx_hash}</span></div>}
            <form className="form" noValidate onSubmit={f.submit(async (v) => {
              const r = await api("/transfers", { method: "POST", body: v });
              setResult(r); toast("Custody transferred on-chain"); f.setValues({ batch_no: "", to_org_id: "", quantity: "" }); stock.reload();
            })}>
              <Field label="Batch" error={f.errors.batch_no}>
                <select value={f.values.batch_no} onChange={f.set("batch_no")}>
                  <option value="">Select…</option>
                  {(stock.data || []).map((s) => <option key={s.stock_id} value={s.batch_no}>{s.batch_no} · {s.brand_name} ({s.quantity_available} units)</option>)}
                </select>
              </Field>
              <Field label="Receiver" error={f.errors.to_org_id}>
                <select value={f.values.to_org_id} onChange={f.set("to_org_id")}>
                  <option value="">Select…</option>
                  {receivers.map((o) => <option key={o.org_id} value={o.org_id}>{o.org_name} ({o.org_type.replace("_", "/")})</option>)}
                </select>
              </Field>
              <Field label="Quantity" error={f.errors.quantity}><input type="number" min="1" value={f.values.quantity} onChange={f.set("quantity")} /></Field>
              <button className="btn" disabled={f.busy}>{f.busy ? "Signing transaction…" : "Transfer"}</button>
            </form>
          </div>
        )}
      </div>
    </>
  );
}
