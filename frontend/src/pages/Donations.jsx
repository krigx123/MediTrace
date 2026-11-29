import { useState } from "react";
import { api, fmtDate, num, short } from "../api";
import { useAuth } from "../auth";
import { DaysLeft, Field, Loading, Status, Table, rules, useApi, useForm, useToast } from "../components/ui";

function Candidates({ req, onDone }) {
  const toast = useToast();
  const c = useApi(`/donations/requests/${req.request_id}/candidates`);
  const remaining = req.quantity_needed - req.matched_qty;
  const accept = async (x) => {
    try {
      await api("/donations/match", { method: "POST", body: { listing_id: x.listing_id, request_id: req.request_id, quantity: Math.min(remaining, x.remaining) } });
      toast("Matched – the donor will ship it"); onDone();
    } catch (e) { toast(e.message, "error"); }
  };
  return (
    <div className="card" style={{ marginTop: 12 }}>
      <h3>Safe donors for {req.brand_name} (nearest first, MongoDB $geoNear)</h3>
      <Loading state={c}>
        <Table rows={c.data} empty="No eligible listings right now." columns={[
          { label: "Donor", key: "donor_name" }, { label: "Distance", render: (x) => x.distance_km != null ? `${x.distance_km} km` : "—" },
          { label: "Batch", key: "batch_no" }, { label: "Available", render: (x) => num(x.remaining) },
          { label: "Shelf life", render: (x) => <DaysLeft days={x.days_to_expiry} /> },
          { label: "", render: (x) => <button className="btn sm" onClick={() => accept(x)}>Accept {Math.min(remaining, x.remaining)}</button> },
        ]} />
      </Loading>
    </div>
  );
}

function NgoView() {
  const toast = useToast();
  const reqs = useApi("/donations/requests");
  const meds = useApi("/medicines");
  const reds = useApi("/donations/redistributions");
  const [open, setOpen] = useState(null);
  const f = useForm({ medicine_id: "", quantity_needed: "" }, { medicine_id: rules.required("Choose a medicine"), quantity_needed: rules.positiveInt });
  const reload = () => { reqs.reload(); reds.reload(); };
  const auto = async () => { const r = await api("/donations/auto-match", { method: "POST" }); toast(`${r.matches.length} automatic matches made`); reload(); };
  const receive = async (r) => { await api(`/donations/redistributions/${r.redistribution_id}/receive`, { method: "POST" }); toast("Receipt confirmed"); reload(); };
  return (
    <>
      <div className="grid" style={{ gridTemplateColumns: "minmax(0,2fr) minmax(0,1fr)" }}>
        <div className="card">
          <div className="row"><h2>Our requests</h2><span className="spacer" /><button className="btn secondary sm" onClick={auto}>Auto-match nearest donors</button></div>
          <Loading state={reqs}>
            <Table rows={reqs.data} empty="No requests yet." columns={[
              { label: "#", key: "request_id" }, { label: "Medicine", key: "brand_name" },
              { label: "Needed", render: (r) => num(r.quantity_needed) }, { label: "Matched", render: (r) => num(r.matched_qty) },
              { label: "Status", render: (r) => <Status value={r.status} /> },
              { label: "", render: (r) => ["OPEN", "PARTIAL"].includes(r.status) && <button className="btn secondary sm" onClick={() => setOpen(open?.request_id === r.request_id ? null : r)}>Find donors</button> },
            ]} />
          </Loading>
          {open && <Candidates req={open} onDone={() => { setOpen(null); reload(); }} />}
        </div>
        <div className="card">
          <h2>Request medicines</h2>
          {f.errors._form && <div className="alert error">{f.errors._form}</div>}
          <form className="form" noValidate onSubmit={f.submit(async (v) => { await api("/donations/requests", { method: "POST", body: v }); toast("Request raised"); f.setValues({ medicine_id: "", quantity_needed: "" }); reload(); })}>
            <Field label="Medicine" error={f.errors.medicine_id} hint="Only schedules that allow donation are listed.">
              <select value={f.values.medicine_id} onChange={f.set("medicine_id")}>
                <option value="">Select…</option>
                {(meds.data || []).filter((m) => m.donation_allowed).map((m) => <option key={m.medicine_id} value={m.medicine_id}>{m.brand_name} ({m.generic_name})</option>)}
              </select>
            </Field>
            <Field label="Quantity needed" error={f.errors.quantity_needed}><input type="number" min="1" value={f.values.quantity_needed} onChange={f.set("quantity_needed")} /></Field>
            <button className="btn" disabled={f.busy}>Raise request</button>
          </form>
        </div>
      </div>
      <Redistributions state={reds} actions={(r) => r.status === "IN_TRANSIT" && <button className="btn sm" onClick={() => receive(r)}>Confirm receipt</button>} />
    </>
  );
}

function Redistributions({ state, actions }) {
  return (
    <div className="card" style={{ marginTop: 16 }}>
      <h2>Redistributions</h2>
      <Loading state={state}>
        <Table rows={state.data} empty="No matches yet." columns={[
          { label: "#", key: "redistribution_id" }, { label: "Medicine", key: "brand_name" }, { label: "Batch", key: "batch_no" },
          { label: "Donor", key: "donor_name" }, { label: "Recipient", key: "ngo_name" }, { label: "Units", render: (r) => num(r.quantity_matched) },
          { label: "Distance", render: (r) => r.distance_km != null ? `${r.distance_km} km` : "—" },
          { label: "Status", render: (r) => <Status value={r.status} /> },
          { label: "Shipment tx", render: (r) => <span className="mono">{short(r.tx_hash, 8)}</span> },
          { label: "", render: actions },
        ]} />
      </Loading>
    </div>
  );
}

function DonorView() {
  const toast = useToast();
  const listings = useApi("/donations/listings");
  const reds = useApi("/donations/redistributions");
  const ship = async (r) => {
    try { const t = await api(`/donations/redistributions/${r.redistribution_id}/ship`, { method: "POST" }); toast(`Shipped on-chain: ${t.tx_hash.slice(0, 14)}…`); reds.reload(); listings.reload(); }
    catch (e) { toast(e.message, "error"); }
  };
  const cancel = async (l) => { await api(`/donations/listings/${l.listing_id}/cancel`, { method: "POST" }); listings.reload(); };
  return (
    <>
      <div className="card">
        <h2>Our donation listings</h2>
        <Loading state={listings}>
          <Table rows={listings.data} empty="Nothing listed. List near-expiry stock from the Inventory page." columns={[
            { label: "#", key: "listing_id" }, { label: "Medicine", key: "brand_name" }, { label: "Batch", key: "batch_no" },
            { label: "Offered", render: (l) => num(l.quantity_offered) }, { label: "Matched", render: (l) => num(l.matched_qty) },
            { label: "Shelf life", render: (l) => <DaysLeft days={l.days_to_expiry} /> }, { label: "Listed", render: (l) => fmtDate(l.listed_on) },
            { label: "Status", render: (l) => <Status value={l.status} /> },
            { label: "", render: (l) => l.status === "OPEN" && Number(l.matched_qty) === 0 && <button className="btn secondary sm" onClick={() => cancel(l)}>Cancel</button> },
          ]} />
        </Loading>
      </div>
      <Redistributions state={reds} actions={(r) => r.status === "MATCHED" && <button className="btn sm" onClick={() => ship(r)}>Ship (on-chain transfer)</button>} />
    </>
  );
}

function InspectorView() {
  const toast = useToast();
  const listings = useApi("/donations/listings");
  const reqs = useApi("/donations/requests");
  const reds = useApi("/donations/redistributions");
  const auto = async () => { const r = await api("/donations/auto-match", { method: "POST" }); toast(`${r.matches.length} automatic matches made`); reqs.reload(); reds.reload(); listings.reload(); };
  return (
    <>
      <div className="row" style={{ marginBottom: 12 }}><span className="spacer" /><button className="btn" onClick={auto}>Run network-wide auto-match</button></div>
      <div className="grid g2">
        <div className="card"><h2>Donatable listings (v_donatable_listings)</h2><Loading state={listings}><Table rows={listings.data} columns={[
          { label: "Donor", key: "donor_name" }, { label: "Medicine", key: "brand_name" }, { label: "Units", key: "quantity_offered" }, { label: "Shelf life", render: (l) => <DaysLeft days={l.days_to_expiry} /> }]} /></Loading></div>
        <div className="card"><h2>Open NGO requests</h2><Loading state={reqs}><Table rows={reqs.data} columns={[
          { label: "NGO", key: "ngo_name" }, { label: "Medicine", key: "brand_name" }, { label: "Needed", key: "quantity_needed" }, { label: "Matched", key: "matched_qty" }, { label: "Status", render: (r) => <Status value={r.status} /> }]} /></Loading></div>
      </div>
      <Redistributions state={reds} actions={() => null} />
    </>
  );
}

export default function Donations() {
  const { user } = useAuth();
  return (
    <>
      <h1>Near-expiry redistribution</h1>
      <p className="muted">Stock is only matched if its schedule allows donation and it still has the minimum shelf life (enforced by <span className="mono">sp_match_redistribution</span>). Donors are ranked by distance using MongoDB's 2dsphere index.</p>
      {user.role === "INSPECTOR" ? <InspectorView /> : user.org_type === "NGO_CLINIC" ? <NgoView /> : <DonorView />}
    </>
  );
}
