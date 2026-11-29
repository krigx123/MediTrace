import { fmtDateTime, num } from "../api";
import { Badge, Loading, Table, useApi } from "../components/ui";

export default function Audit() {
  const a = useApi("/audit");
  return (
    <>
      <h1>Stock audit log</h1>
      <p className="muted">Written only by the <span className="mono">trg_stock_audit_ins/upd</span> triggers; append-only (updates and deletes are rejected by triggers).</p>
      <div className="card">
        <Loading state={a}>
          <Table rows={a.data} columns={[
            { label: "#", key: "audit_id" }, { label: "When", render: (x) => fmtDateTime(x.changed_at) },
            { label: "Batch", key: "batch_no" }, { label: "Holder", key: "org_name" }, { label: "Event", key: "change_type" },
            { label: "Old → new", render: (x) => `${x.old_quantity == null ? "—" : num(x.old_quantity)} → ${num(x.new_quantity)}` },
            { label: "Change", render: (x) => <Badge tone={x.quantity_change < 0 ? "danger" : "ok"}>{x.quantity_change > 0 ? "+" : ""}{num(x.quantity_change)}</Badge> },
            { label: "By", render: (x) => x.changed_by || "system" },
          ]} />
        </Loading>
      </div>
    </>
  );
}
