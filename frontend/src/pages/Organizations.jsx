import { api, fmtDate } from "../api";
import { Loading, Status, Table, useApi, useToast } from "../components/ui";

export default function Organizations() {
  const toast = useToast();
  const o = useApi("/orgs");
  const set = async (org, status) => { await api(`/orgs/${org.org_id}/verification`, { method: "POST", body: { status } }); toast(`${org.org_name}: ${status}`); o.reload(); };
  return (
    <>
      <h1>Organisations</h1>
      <p className="muted">Inspectors verify each organisation's drug licence / NGO registration before it can transact.</p>
      <div className="card">
        <Loading state={o}>
          <Table rows={o.data} columns={[
            { label: "Organisation", render: (x) => <><b>{x.org_name}</b><div className="muted small">{x.contact_email}</div></> },
            { label: "Type", key: "org_type" }, { label: "Licence", render: (x) => <span className="mono">{x.licence_no}</span> },
            { label: "City", key: "city" }, { label: "Wallet", render: (x) => <span className="mono">{x.wallet_address?.slice(0, 10)}…</span> },
            { label: "Since", render: (x) => fmtDate(x.created_at) }, { label: "Status", render: (x) => <Status value={x.verification_status} /> },
            { label: "", render: (x) => (
              <div className="row">
                {x.verification_status !== "VERIFIED" && <button className="btn sm" onClick={() => set(x, "VERIFIED")}>Verify</button>}
                {x.verification_status !== "REJECTED" && <button className="btn secondary sm" onClick={() => set(x, "REJECTED")}>Reject</button>}
              </div>) },
          ]} />
        </Loading>
      </div>
    </>
  );
}
