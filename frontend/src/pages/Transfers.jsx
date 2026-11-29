import { Link } from "react-router-dom";
import { fmtDateTime, num, short } from "../api";
import { Badge, Loading, Status, Table, useApi } from "../components/ui";

export default function Transfers() {
  const t = useApi("/transfers");
  return (
    <>
      <h1>Custody history</h1>
      <p className="muted">Every row is mirrored by a <span className="mono">CustodyTransferred</span> event on the blockchain (tx hash shown).</p>
      <div className="card">
        <Loading state={t}>
          <Table rows={t.data} columns={[
            { label: "Time", render: (r) => fmtDateTime(r.transfer_time) },
            { label: "Batch", render: (r) => <Link to={`/batch/${r.batch_no}`}>{r.batch_no}</Link> }, { label: "Medicine", key: "brand_name" },
            { label: "From", key: "from_org" }, { label: "To", key: "to_org" }, { label: "Units", render: (r) => num(r.quantity) },
            { label: "Dir.", render: (r) => <Badge tone={r.direction === "IN" ? "ok" : "info"}>{r.direction}</Badge> },
            { label: "Tx hash", render: (r) => <span className="mono" title={r.tx_hash}>{short(r.tx_hash)}</span> },
            { label: "Status", render: (r) => <Status value={r.status} /> },
          ]} />
        </Loading>
      </div>
    </>
  );
}
