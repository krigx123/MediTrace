import { Link } from "react-router-dom";
import { api, fmtDate, num } from "../api";
import { useAuth } from "../auth";
import { Badge, DaysLeft, Loading, Status, Table, useApi, useToast } from "../components/ui";

export default function ExpiryAlerts() {
  const { user } = useAuth();
  const toast = useToast();
  const a = useApi("/alerts/expiry");
  const run = async () => { const r = await api("/alerts/expiry/run", { method: "POST" }); toast(`Scan complete: ${r.open_alerts} open alerts`); a.reload(); };
  const ack = async (x) => { await api(`/alerts/expiry/${x.alert_id}/ack`, { method: "POST" }); a.reload(); };
  return (
    <>
      <div className="row"><h1>Near-expiry alerts</h1><span className="spacer" /><button className="btn secondary" onClick={run}>Run expiry scan now</button></div>
      <p className="muted">The MySQL event <span className="mono">ev_daily_expiry_scan</span> runs <span className="mono">sp_generate_expiry_alerts()</span> every night and flags stock at 90, 60 and 30 days before expiry. The tightest open level is shown.</p>
      <div className="card">
        <Loading state={a}>
          <Table rows={a.data} empty="No near-expiry stock." columns={[
            { label: "Level", render: (x) => <Badge tone={x.alert_level === 30 ? "danger" : x.alert_level === 60 ? "warn" : "info"}>≤ {x.alert_level} days</Badge> },
            { label: "Batch", render: (x) => <Link to={`/batch/${x.batch_no}`}>{x.batch_no}</Link> }, { label: "Medicine", key: "brand_name" },
            ...(user.role === "INSPECTOR" ? [{ label: "Holder", key: "org_name" }] : []),
            { label: "Units", render: (x) => num(x.quantity_available) },
            { label: "Expiry", render: (x) => <>{fmtDate(x.expiry_date)} <DaysLeft days={x.days_to_expiry} /></> },
            { label: "Donation", render: (x) => !x.donation_allowed ? <Badge tone="danger">Sched. {x.schedule_code}: blocked</Badge>
              : x.days_to_expiry < x.min_shelf_life_days ? <Badge tone="danger">&lt; {x.min_shelf_life_days} days: blocked</Badge> : <Badge tone="ok">can be donated</Badge> },
            { label: "Status", render: (x) => <Status value={x.status} /> },
            { label: "", render: (x) => user.role !== "INSPECTOR" && x.status === "OPEN" && <button className="btn secondary sm" onClick={() => ack(x)}>Acknowledge</button> },
          ]} />
        </Loading>
      </div>
      {["PHARMACY", "DISTRIBUTOR"].includes(user.org_type) && <p className="muted">To donate eligible stock, use <Link to="/inventory">Inventory → List for donation</Link>.</p>}
    </>
  );
}
