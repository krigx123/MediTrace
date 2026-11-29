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
    await api(`/prescriptions/${res.prescription_id}/confirm`, { method: "POST", body: { medicine_ids: res.extracted_medicines.map((m) => m.matched_medicine_id) } });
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
              <Table rows={res.extracted_medicines} empty="No catalogue medicines recognised." columns={[
                { label: "Text read", key: "raw_name" }, { label: "Matched medicine", key: "matched_name" },
                { label: "Confidence", render: (m) => <Badge tone={m.confidence >= 0.85 ? "ok" : m.confidence >= 0.7 ? "warn" : "danger"}>{Math.round(m.confidence * 100)}%</Badge> },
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
          <Table rows={res.nearby_stock} empty="No pharmacy currently holds these medicines." columns={[
            { label: "Pharmacy", key: "org_name" }, { label: "Medicine", key: "brand_name" }, { label: "Units", render: (r) => num(r.units) },
            { label: "Distance", render: (r) => r.distance_km != null ? `${r.distance_km} km` : "—" },
          ]} />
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
