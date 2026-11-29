import { api } from "../api";
import { useAuth } from "../auth";
import { Badge, Field, Loading, Table, rules, useApi, useForm, useToast } from "../components/ui";

export default function Medicines() {
  const { user } = useAuth();
  const toast = useToast();
  const meds = useApi("/medicines");
  const sch = useApi("/schedules");
  const isMfr = user.org_type === "MANUFACTURER" && user.verification_status === "VERIFIED";
  const f = useForm({ brand_name: "", generic_name: "", strength: "", dosage_form: "Tablet", schedule_code: "OTC", atc_code: "" }, {
    brand_name: rules.required(), generic_name: rules.required(),
    atc_code: (v) => (v && !/^[A-Za-z][0-9]{2}([A-Za-z]([A-Za-z]([0-9]{2})?)?)?$/.test(v) ? "ATC format e.g. N02BE01" : null),
  });
  return (
    <>
      <h1>Medicines</h1>
      <p className="muted">Each medicine is classified under a drug schedule. The schedule decides whether it may be donated and the minimum shelf life required.</p>
      <div className="grid" style={{ gridTemplateColumns: isMfr ? "minmax(0,2fr) minmax(0,1fr)" : "1fr" }}>
        <div className="card">
          <Loading state={meds}>
            <Table rows={meds.data} columns={[
              { label: "Brand", render: (m) => <b>{m.brand_name}</b> },
              { label: "Generic", render: (m) => `${m.generic_name} ${m.strength || ""}` },
              { label: "Form", key: "dosage_form" }, { label: "ATC", key: "atc_code" },
              { label: "Schedule", render: (m) => <Badge tone={m.donation_allowed ? "ok" : "danger"}>{m.schedule_code}{m.donation_allowed ? " · donatable" : " · no donation"}</Badge> },
              { label: "Manufacturer", key: "manufacturer" }, { label: "Batches", key: "batch_count" },
            ]} />
          </Loading>
        </div>
        {isMfr && (
          <div className="card">
            <h2>Register a medicine</h2>
            {f.errors._form && <div className="alert error">{f.errors._form}</div>}
            <form className="form" noValidate onSubmit={f.submit(async (v) => {
              await api("/medicines", { method: "POST", body: v });
              toast("Medicine registered"); f.setValues({ ...v, brand_name: "", generic_name: "", strength: "", atc_code: "" }); meds.reload();
            })}>
              <Field label="Brand name" error={f.errors.brand_name}><input value={f.values.brand_name} onChange={f.set("brand_name")} /></Field>
              <Field label="Generic name" error={f.errors.generic_name}><input value={f.values.generic_name} onChange={f.set("generic_name")} /></Field>
              <div className="form-row">
                <Field label="Strength" error={f.errors.strength}><input value={f.values.strength} onChange={f.set("strength")} placeholder="500 mg" /></Field>
                <Field label="Dosage form" error={f.errors.dosage_form}>
                  <select value={f.values.dosage_form} onChange={f.set("dosage_form")}>
                    {["Tablet", "Capsule", "Syrup", "Injection", "Ointment", "Drops", "Inhaler", "Powder"].map((x) => <option key={x}>{x}</option>)}
                  </select>
                </Field>
              </div>
              <div className="form-row">
                <Field label="Schedule" error={f.errors.schedule_code}>
                  <select value={f.values.schedule_code} onChange={f.set("schedule_code")}>
                    {(sch.data || []).map((s) => <option key={s.schedule_code} value={s.schedule_code}>{s.schedule_code}</option>)}
                  </select>
                </Field>
                <Field label="ATC code" error={f.errors.atc_code}><input value={f.values.atc_code} onChange={f.set("atc_code")} placeholder="N02BE01" /></Field>
              </div>
              <p className="muted small">{(sch.data || []).find((s) => s.schedule_code === f.values.schedule_code)?.description}</p>
              <button className="btn" disabled={f.busy}>Register medicine</button>
            </form>
          </div>
        )}
      </div>
    </>
  );
}
