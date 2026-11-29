import { Link, useParams } from "react-router-dom";
import { fmtDate, fmtDateTime, num } from "../api";
import { DaysLeft, Loading, Status, Table, useApi } from "../components/ui";

export default function BatchDetail() {
  const { batchNo } = useParams();
  const s = useApi(`/batches/${encodeURIComponent(batchNo)}`);
  const c = useApi(`/batches/${encodeURIComponent(batchNo)}/chain`);
  return (
    <Loading state={s}>
      {s.data && (() => {
        const { batch: b, timeline, holders } = s.data;
        return (
          <>
            <div className="row"><h1>{b.brand_name} · batch {b.batch_no}</h1><Status value={b.expiry_status} /></div>
            <p className="muted">{b.generic_name} {b.strength} {b.dosage_form} · manufactured by {b.manufacturer}</p>
            <div className="grid g2">
              <div className="card">
                <h3>Batch record</h3>
                <table><tbody>
                  <tr><th>Manufactured</th><td>{fmtDate(b.mfg_date)}</td></tr>
                  <tr><th>Expires</th><td>{fmtDate(b.expiry_date)} <DaysLeft days={b.days_to_expiry} /></td></tr>
                  <tr><th>Quantity produced</th><td>{num(b.quantity_produced)}</td></tr>
                  <tr><th>Schedule</th><td>{b.schedule_code}</td></tr>
                  <tr><th>SHA-256 (MySQL)</th><td className="mono hash">{b.batch_hash}</td></tr>
                  <tr><th>SHA-256 (on-chain)</th><td className="mono hash">{c.data?.record ? c.data.record.batch_hash : c.error ? "unavailable" : "…"}</td></tr>
                  <tr><th>Registration tx</th><td className="mono hash">{b.reg_tx_hash}</td></tr>
                </tbody></table>
                <div className="row" style={{ marginTop: 12 }}>
                  <img alt="QR code" width="120" src={`/api/batches/${b.batch_no}/qr.png`} />
                  <Link className="btn secondary" to={`/verify/${b.batch_no}`}>Verify this batch</Link>
                </div>
              </div>
              <div className="card">
                <h3>Provenance timeline</h3>
                <ul className="timeline">
                  <li><b>Registered by {b.manufacturer}</b><div className="muted small">{fmtDateTime(b.registered_at)} · {num(b.quantity_produced)} units</div></li>
                  {timeline.map((t) => (
                    <li key={t.transfer_id}><b>{t.from_org} → {t.to_org}</b> · {num(t.quantity)} units
                      <div className="muted small">{fmtDateTime(t.transfer_time)} · <span className="mono">{t.tx_hash.slice(0, 18)}…</span></div></li>
                  ))}
                </ul>
                <h3 style={{ marginTop: 10 }}>Current holders</h3>
                <Table rows={holders} columns={[{ label: "Organisation", key: "org_name" }, { label: "Type", key: "org_type" }, { label: "Units", render: (h) => num(h.quantity_available) }]} />
              </div>
            </div>
            <div className="card" style={{ marginTop: 16 }}>
              <h3>On-chain custody events (read live from the smart contract)</h3>
              {c.error ? <div className="alert warn">{c.error.message}</div> : (
                <Table rows={c.data?.events} empty="No CustodyTransferred events." columns={[
                  { label: "Block", key: "block" }, { label: "From wallet", render: (e) => <span className="mono">{e.from}</span> },
                  { label: "To wallet", render: (e) => <span className="mono">{e.to}</span> }, { label: "Qty", key: "quantity" },
                  { label: "Tx", render: (e) => <span className="mono">{e.tx_hash.slice(0, 14)}…</span> },
                ]} />
              )}
            </div>
          </>
        );
      })()}
    </Loading>
  );
}
