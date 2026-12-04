import { BarElement, CategoryScale, Chart as ChartJS, Legend, LinearScale, Tooltip } from "chart.js";
import { Bar } from "react-chartjs-2";
import { Link } from "react-router-dom";
import { api, num } from "../api";
import { useAuth } from "../auth";
import { Badge, DaysLeft, Loading, Table, useApi, useToast } from "../components/ui";

ChartJS.register(BarElement, CategoryScale, LinearScale, Tooltip, Legend);
const RISK_TONE = { HIGH: "danger", MEDIUM: "warn", LOW: "ok", EXPIRED: "danger" };

export function Sparkline({ values, width = 110, height = 26 }) {
  if (!values || !values.length) return null;
  const max = Math.max(...values, 1);
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * width},${height - (v / max) * (height - 2) - 1}`).join(" ");
  return (
    <svg width={width} height={height} aria-label="daily sales, last 30 days" role="img">
      <polyline points={pts} fill="none" stroke="#0f766e" strokeWidth="1.5" />
    </svg>
  );
}

export default function Forecast() {
  const { user } = useAuth();
  const toast = useToast();
  const f = useApi("/forecast");
  const canList = ["PHARMACY", "DISTRIBUTOR"].includes(user.org_type) && user.verification_status === "VERIFIED";
  const autoList = async () => {
    const r = await api("/forecast/auto-list", { method: "POST" });
    toast(r.listings.length ? `Listed ${r.listings.reduce((a, b) => a + b.quantity, 0)} units across ${r.listings.length} batches for donation` : "Nothing new to list: surplus is already listed or not donatable");
    f.reload();
  };
  const rows = f.data?.rows || [];
  const top = rows.filter((r) => r.risk !== "LOW").slice(0, 10);
  return (
    <>
      <div className="row"><h1>Waste-risk forecast</h1><span className="spacer" />
        {canList && <button className="btn" onClick={autoList}>Auto-list forecast surplus for donation</button>}</div>
      <p className="muted">For each stock line, a linear trend is fitted to the last {f.data?.window_days || 30} days of net sales (audited stock decreases minus transfers out)
        and projected to the expiry date. The result is the number of units expected to be <b>left unsold when the batch expires</b>. Only stock within 120 days of expiry is proposed for donation.</p>
      <Loading state={f}>
        {f.data && (
          <>
            <div className="grid g4">
              <div className="card kpi"><div className="label">Units at risk of expiring unsold</div><div className="value" style={{ color: "var(--danger)" }}>{num(f.data.summary.units_at_risk)}</div></div>
              <div className="card kpi"><div className="label">High-risk lines</div><div className="value">{f.data.summary.HIGH}</div></div>
              <div className="card kpi"><div className="label">Medium-risk lines</div><div className="value">{f.data.summary.MEDIUM}</div></div>
              <div className="card kpi"><div className="label">On track</div><div className="value" style={{ color: "var(--ok)" }}>{f.data.summary.LOW}</div></div>
            </div>
            {top.length > 0 && (
              <div className="card" style={{ marginTop: 16 }}>
                <h3>Projected sales vs. surplus at expiry</h3>
                <Bar height={90} data={{
                  labels: top.map((r) => `${r.brand_name} · ${r.batch_no}${user.role === "INSPECTOR" ? " · " + r.org_name : ""}`),
                  datasets: [
                    { label: "Projected to sell", data: top.map((r) => r.projected_sales), backgroundColor: "#12a150", borderRadius: 4 },
                    { label: "Projected to expire unsold", data: top.map((r) => r.projected_surplus), backgroundColor: "#d92d20", borderRadius: 4 },
                  ],
                }} options={{ indexAxis: "y", responsive: true, scales: { x: { stacked: true }, y: { stacked: true } } }} />
              </div>
            )}
            <div className="card" style={{ marginTop: 16 }}>
              <Table rows={rows} empty="No pharmacy stock to forecast." columns={[
                { label: "Risk", render: (r) => <Badge tone={RISK_TONE[r.risk]}>{r.risk}</Badge> },
                { label: "Batch", render: (r) => <><Link to={`/batch/${r.batch_no}`}>{r.batch_no}</Link><div className="muted small">{r.brand_name}</div></> },
                ...(user.role === "INSPECTOR" ? [{ label: "Holder", key: "org_name" }] : []),
                { label: "On hand", render: (r) => num(r.quantity_available) },
                { label: "Expiry", render: (r) => <DaysLeft days={r.days_left} /> },
                { label: "Sales (30 d)", render: (r) => <Sparkline values={r.history} /> },
                { label: "Rate / day", render: (r) => <>{r.daily_rate_now}<div className="muted small">{r.method}</div></> },
                { label: "Sell-out date", render: (r) => r.sell_out_date || "—" },
                { label: "Unsold at expiry", render: (r) => <b style={{ color: r.projected_surplus ? "var(--danger)" : "inherit" }}>{num(r.projected_surplus)}</b> },
                { label: "Recommendation", render: (r) => <span className="small">{r.advice}</span> },
              ]} />
            </div>
          </>
        )}
      </Loading>
    </>
  );
}
