import { ArcElement, BarElement, CategoryScale, Chart as ChartJS, Legend, LinearScale, LineElement, PointElement, Tooltip } from "chart.js";
import { Bar, Doughnut } from "react-chartjs-2";
import { Link } from "react-router-dom";
import { num } from "../api";
import { useAuth } from "../auth";
import { can } from "../auth";
import { Badge, Loading, useApi } from "../components/ui";

ChartJS.register(ArcElement, BarElement, CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Legend);

const BUCKET_ORDER = ["Expired", "0-30 days", "31-60 days", "61-90 days", "> 90 days"];
const BUCKET_COLOR = ["#b42318", "#d92d20", "#f79009", "#fdb022", "#12a150"];
const SCAN_COLOR = { GENUINE: "#12a150", TAMPERED: "#d92d20", DUPLICATE: "#f79009", UNKNOWN: "#667085" };

export default function Dashboard() {
  const { user } = useAuth();
  const s = useApi("/dashboard");
  const fc = useApi(can(user, "forecast") ? "/forecast" : null);
  const d = s.data;
  return (
    <>
      <h1>Dashboard</h1>
      <p className="muted">{user.role === "INSPECTOR" ? "Network-wide view for the regulator." : `Live view for ${user.org_name}.`}</p>
      <Loading state={s}>
        {d && (
          <>
            <div className="grid g4">
              <div className="card kpi"><div className="label">Batches held</div><div className="value">{num(d.kpi.batches)}</div></div>
              <div className="card kpi"><div className="label">Units in stock</div><div className="value">{num(d.kpi.units)}</div></div>
              <div className="card kpi"><div className="label">Near expiry (≤ 90 days)</div><div className="value" style={{ color: "var(--warn)" }}>{num(d.kpi.near_expiry_units)}</div>
                <Link to="/expiry" className="small">{d.open_expiry_alerts} stock line{d.open_expiry_alerts === 1 ? "" : "s"} flagged →</Link></div>
              {user.role === "INSPECTOR"
                ? <div className="card kpi"><div className="label">Organisations awaiting verification</div><div className="value">{d.pending_orgs}</div><Link to="/organizations" className="small">Review →</Link></div>
                : <div className="card kpi"><div className="label">Counterfeit alerts raised</div><div className="value" style={{ color: "var(--danger)" }}>{d.counterfeit.reduce((a, b) => a + b.alerts, 0)}</div><Link to="/counterfeit" className="small">View →</Link></div>}
            </div>
            <div className="grid g3" style={{ marginTop: 16 }}>
              <div className="card">
                <h3>Stock by time to expiry</h3>
                <Bar data={{
                  labels: BUCKET_ORDER,
                  datasets: [{ label: "Units", data: BUCKET_ORDER.map((b) => Number(d.expiry_buckets.find((x) => x.bucket === b)?.units || 0)), backgroundColor: BUCKET_COLOR, borderRadius: 6 }],
                }} options={{ plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true } } }} />
              </div>
              <div className="card">
                <h3>Units by medicine</h3>
                <Bar data={{ labels: d.by_medicine.map((x) => x.brand_name), datasets: [{ label: "Units", data: d.by_medicine.map((x) => Number(x.units)), backgroundColor: "#0f766e", borderRadius: 6 }] }}
                  options={{ indexAxis: "y", plugins: { legend: { display: false } } }} />
              </div>
              <div className="card">
                <h3>Verification scans (MongoDB)</h3>
                {d.scans.length ? (
                  <Doughnut data={{ labels: d.scans.map((x) => x._id), datasets: [{ data: d.scans.map((x) => x.scans), backgroundColor: d.scans.map((x) => SCAN_COLOR[x._id]) }] }}
                    options={{ plugins: { legend: { position: "bottom" } } }} />
                ) : <div className="empty">No scans yet.</div>}
              </div>
            </div>
            {fc.data && (
              <div className="card" style={{ marginTop: 16 }}>
                <div className="row"><h3 style={{ margin: 0 }}>Waste-risk forecast</h3><span className="spacer" /><Link to="/forecast" className="small">Open forecast →</Link></div>
                <p className="muted small" style={{ marginTop: 4 }}>
                  <b style={{ color: "var(--danger)" }}>{num(fc.data.summary.units_at_risk)}</b> units are projected to expire unsold at current sales rates.
                </p>
                <table><thead><tr><th>Risk</th><th>Batch</th><th>Medicine</th>{user.role === "INSPECTOR" && <th>Holder</th>}<th>Unsold at expiry</th><th>Recommendation</th></tr></thead>
                  <tbody>{fc.data.rows.filter((r) => r.risk !== "LOW").slice(0, 5).map((r) => (
                    <tr key={r.stock_id}><td><Badge tone={r.risk === "MEDIUM" ? "warn" : "danger"}>{r.risk}</Badge></td><td>{r.batch_no}</td><td>{r.brand_name}</td>
                      {user.role === "INSPECTOR" && <td>{r.org_name}</td>}<td>{num(r.projected_surplus)}</td><td className="small">{r.advice}</td></tr>))}</tbody></table>
              </div>
            )}
            <div className="grid g2" style={{ marginTop: 16 }}>
              <div className="card">
                <h3>Redistribution pipeline</h3>
                {d.redistribution.length ? (
                  <table><thead><tr><th>Status</th><th>Matches</th><th>Units</th></tr></thead>
                    <tbody>{d.redistribution.map((r) => <tr key={r.status}><td>{r.status}</td><td>{r.n}</td><td>{num(r.units)}</td></tr>)}</tbody></table>
                ) : <div className="empty">No redistributions yet.</div>}
              </div>
              <div className="card">
                <h3>Custody transfers, last 90 days</h3>
                {d.transfers_30d.length ? (
                  <Bar data={{ labels: d.transfers_30d.map((x) => x.day), datasets: [{ label: "Units moved", data: d.transfers_30d.map((x) => Number(x.units)), backgroundColor: "#175cd3", borderRadius: 6 }] }}
                    options={{ plugins: { legend: { display: false } } }} />
                ) : <div className="empty">No transfers in the last 90 days.</div>}
              </div>
            </div>
          </>
        )}
      </Loading>
    </>
  );
}
