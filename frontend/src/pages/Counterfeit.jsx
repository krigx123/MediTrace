import { Link } from "react-router-dom";
import { api, fmtDateTime } from "../api";
import { useAuth } from "../auth";
import { Loading, Status, Table, useApi, useToast } from "../components/ui";

export default function Counterfeit() {
  const { user } = useAuth();
  const toast = useToast();
  const a = useApi("/alerts/counterfeit");
  const scans = useApi("/scans?suspicious=1");
  const setStatus = async (x, status) => { await api(`/alerts/counterfeit/${x.cf_alert_id}/resolve`, { method: "POST", body: { status } }); toast("Alert updated"); a.reload(); };
  return (
    <>
      <h1>Counterfeit alerts</h1>
      <p className="muted">Raised automatically when a scan finds a tampered record (hash mismatch), a cloned label (duplicate) or a code that was never registered (unknown).</p>
      <div className="card">
        <Loading state={a}>
          <Table rows={a.data} empty="No alerts." columns={[
            { label: "#", key: "cf_alert_id" }, { label: "Raised", render: (x) => fmtDateTime(x.raised_at) },
            { label: "Type", render: (x) => <Status value={x.alert_type} /> },
            { label: "Code scanned", render: (x) => x.batch_no ? <Link to={`/batch/${x.batch_no}`}>{x.scanned_code}</Link> : <span className="mono">{x.scanned_code}</span> },
            { label: "Medicine", render: (x) => x.brand_name || "—" },
            { label: "Raised by", render: (x) => x.raised_by ? `${x.raised_by}${x.raised_by_org ? " · " + x.raised_by_org : ""}` : "public scan" },
            { label: "Resolution", render: (x) => <Status value={x.resolution_status} /> },
            { label: "", render: (x) => user.role === "INSPECTOR" && x.resolution_status !== "RESOLVED" && (
              <div className="row">
                {x.resolution_status === "OPEN" && <button className="btn secondary sm" onClick={() => setStatus(x, "INVESTIGATING")}>Investigate</button>}
                <button className="btn sm" onClick={() => setStatus(x, "RESOLVED")}>Resolve</button>
                <button className="btn secondary sm" onClick={() => setStatus(x, "FALSE_POSITIVE")}>False positive</button>
              </div>) },
          ]} />
        </Loading>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <h2>Suspicious scans (MongoDB scan_logs)</h2>
        <Loading state={scans}>
          <Table rows={scans.data?.scans} empty="No suspicious scans." columns={[
            { label: "Time", render: (x) => fmtDateTime(x.scanned_at) }, { label: "Code", key: "batch_no" },
            { label: "Result", render: (x) => <Status value={x.result} /> }, { label: "Channel", key: "channel" },
            { label: "DB hash", render: (x) => <span className="mono">{x.recomputed_hash ? x.recomputed_hash.slice(0, 12) + "…" : "—"}</span> },
            { label: "Chain hash", render: (x) => <span className="mono">{x.chain_hash ? x.chain_hash.slice(0, 12) + "…" : "—"}</span> },
          ]} />
        </Loading>
      </div>
    </>
  );
}
