import { useState } from "react";
import { api, fmtDateTime, num } from "../api";
import { Badge, Field, Loading, Table, useApi, useToast } from "../components/ui";

export default function Prescriptions() {
  const toast = useToast();
  const list = useApi("/prescriptions");
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState(null);
  const pick = (e) => {
    const f = e.target.files[0];
    setErr(null); setRes(null);
    if (!f) return;
    if (!["image/png", "image/jpeg", "image/webp"].includes(f.type)) { setErr("Only PNG, JPEG or WEBP images"); return; }
    if (f.size > 5 * 1024 * 1024) { setErr("Image must be under 5 MB"); return; }
    setFile(f); setPreview(URL.createObjectURL(f));
  };
  const upload = async (e) => {
    e.preventDefault();
    if (!file) { setErr("Choose a prescription image first"); return; }
    const form = new FormData(); form.append("image", file);
    setBusy(true);
    try { setRes(await api("/prescriptions", { method: "POST", form })); list.reload(); } catch (x) { setErr(x.message); } finally { setBusy(false); }
  };
  const confirm = async () => {
    await api(`/prescriptions/${res.prescription_id}/confirm`, { method: "POST", body: { medicine_ids: res.extracted_medicines.flatMap((m) => m.medicine_ids || [m.matched_medicine_id]) } });
    toast("Medicines confirmed"); list.reload();
  };
  return (
    <>
      <h1>Prescription OCR</h1>
      <p className="muted">Tesseract reads the prescription and rapidfuzz matches medicine names against the catalogue. OCR is assistive only: confirm before acting. Images and text are stored AES-256 encrypted in MongoDB and never go on-chain.</p>
      <div className="grid g2">
        <div className="card">
          <form className="form" onSubmit={upload}>
            <Field label="Prescription image" error={err}><input type="file" accept="image/png,image/jpeg,image/webp" onChange={pick} /></Field>
            {preview && <img src={preview} alt="preview" style={{ maxWidth: "100%", maxHeight: 260, objectFit: "contain", border: "1px solid var(--border)", borderRadius: 8 }} />}
            <button className="btn" disabled={busy}>{busy ? "Reading prescription…" : "Upload & extract"}</button>
          </form>
        </div>
        <div className="card">
          <h2>Extracted medicines</h2>
          {!res ? <div className="empty">Upload a prescription to see results.</div> : (
            <>
              <p className="small muted" style={{ marginTop: 0 }}>
                {res.extracted_medicines.length} medicine{res.extracted_medicines.length === 1 ? "" : "s"} recognised, in prescription order.
              </p>
              <Table rows={res.extracted_medicines.map((m, i) => ({ ...m, id: i }))} empty="No catalogue medicines recognised." columns={[
                { label: "#", render: (m) => m.id + 1 },
                { label: "Text read", render: (m) => (
                  <>
                    <div>{m.raw_name}</div>
                    {m.generic_line && <div className="small muted">also read: {m.generic_line}</div>}
                  </>
                ) },
                { label: "Matched medicine", render: (m) => (
                  <>
                    <div><b>{m.matched_name}</b></div>
                    <Badge tone={m.match_type === "generic" ? "info" : ""}>{m.match_type === "generic" ? "generic: any listed brand" : "brand"}</Badge>
                  </>
                ) },
                { label: "Confidence", render: (m) => <Badge tone={m.confidence >= 0.95 ? "ok" : "warn"}>{Math.round(m.confidence * 100)}%</Badge> },
              ]} />
              {res.extracted_medicines.length > 0 && <button className="btn" style={{ marginTop: 10 }} onClick={confirm}>Confirm these medicines</button>}
              <details style={{ marginTop: 10 }}><summary className="small">Raw OCR text</summary><pre className="mono" style={{ whiteSpace: "pre-wrap" }}>{res.ocr_text}</pre></details>
            </>
          )}
        </div>
      </div>
      {res && (
        <div className="card" style={{ marginTop: 16 }}>
          <h2>Nearby pharmacies with stock</h2>
          <p className="small muted" style={{ marginTop: 0 }}>
            Pharmacies holding the most prescribed medicines first, then the nearest (MongoDB $geoNear). Units are current unexpired stock.
          </p>
          {(res.pharmacies || []).length === 0 ? <div className="empty">No pharmacy currently holds these medicines.</div> : (
            <div className="grid g3">
              {res.pharmacies.map((p, i) => <PharmacyCard key={p.org_id} p={p} best={i === 0 && p.covered === p.total} />)}
            </div>
          )}
        </div>
      )}
      <div className="card" style={{ marginTop: 16 }}>
        <h2>Previous uploads</h2>
        <Loading state={list}>
          <Table rows={list.data} columns={[
            { label: "Uploaded", render: (p) => fmtDateTime(p.uploaded_at) },
            { label: "Medicines", render: (p) => p.extracted_medicines.map((m) => m.matched_name).join(", ") || "—" },
            { label: "Confirmed", render: (p) => <Badge tone={p.confirmed_by_user ? "ok" : "warn"}>{p.confirmed_by_user ? "yes" : "pending review"}</Badge> },
          ]} />
        </Loading>
      </div>
    </>
  );
}

function PharmacyCard({ p, best }) {
  const full = p.covered === p.total;
  return (
    <div className="card" style={{ boxShadow: "none", borderColor: best ? "var(--ok)" : undefined, borderWidth: best ? 2 : 1 }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "flex-start" }}>
        <div>
          <div style={{ fontWeight: 700 }}>{p.org_name}</div>
          <div className="small muted">{p.distance_km != null ? `${p.distance_km} km away` : "distance unknown"}{best ? " · best option" : ""}</div>
        </div>
        <Badge tone={full ? "ok" : "warn"}>{p.covered} / {p.total} medicines</Badge>
      </div>
      <div style={{ height: 6, background: "var(--surface-2)", border: "1px solid var(--border)", borderRadius: 999, margin: "10px 0", overflow: "hidden" }}>
        <div style={{ width: `${(100 * p.covered) / p.total}%`, height: "100%", background: full ? "var(--ok)" : "var(--warn)" }} />
      </div>
      <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
        {p.medicines.map((m) => (
          <li key={m.item} style={{ display: "flex", justifyContent: "space-between", gap: 8, padding: "3px 0" }}>
            <span>✓ {m.brand_name}</span>
            <span className="small muted">
              {num(m.units)} units{m.soonest_expiry_days <= 30 ? <> · <span style={{ color: "var(--warn)" }}>expires in {m.soonest_expiry_days} d</span></> : ""}
            </span>
          </li>
        ))}
        {p.missing.map((name) => (
          <li key={name} style={{ padding: "3px 0", color: "var(--danger)" }}>✗ {name} <span className="small">not in stock</span></li>
        ))}
      </ul>
    </div>
  );
}
