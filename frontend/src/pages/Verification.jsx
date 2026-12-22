import { useEffect, useState } from "react";
import { CircleMarker, MapContainer, useMap, useMapEvents } from "react-leaflet";
import BaseTiles from "../components/BaseTiles";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { Field, Loading, Status, rules, useApi, useForm } from "../components/ui";
import { Steps } from "./Register";

const R = {
  licence_no: (v) => (!/^[A-Za-z0-9/-]{5,40}$/.test(v || "") ? "5-40 characters: letters, digits, '/' or '-'" : null),
  address: (v) => (!v || v.trim().length < 5 ? "Enter the full street address" : null),
  city: rules.required(), state: rules.required(),
  contact_email: rules.email,
  latitude: (v) => (v === "" || isNaN(v) || v < -90 || v > 90 ? "Pick your location on the map" : null),
  longitude: (v) => (v === "" || isNaN(v) || v < -180 || v > 180 ? "Pick your location on the map" : null),
};

const LICENCE_HINT = {
  MANUFACTURER: "Drug manufacturing licence (Form 25/28), e.g. KA-MFG-2026-0001",
  DISTRIBUTOR: "Wholesale drug licence (Form 20B/21B), e.g. KA-WHL-2026-0001",
  PHARMACY: "Retail drug licence (Form 20/21), e.g. KA-RET-2026-0001",
  NGO_CLINIC: "NGO / trust registration (12A, 80G or Darpan ID), e.g. NGO-KA-12A-2026-001",
};

function Picker({ lat, lng, onPick }) {
  useMapEvents({ click: (e) => onPick(e.latlng.lat, e.latlng.lng) });
  const map = useMap();
  useEffect(() => { if (lat !== "" && lng !== "") map.setView([+lat, +lng], Math.max(map.getZoom(), 15)); }, [lat, lng, map]);
  return lat !== "" && lng !== "" ? <CircleMarker center={[+lat, +lng]} radius={10} pathOptions={{ color: "white", weight: 3, fillColor: "#0f766e", fillOpacity: 1 }} /> : null;
}

export default function Verification() {
  const { user, refresh } = useAuth();
  const [params] = useSearchParams();
  const s = useApi("/auth/verification");
  return (
    <>
      <h1>Organisation verification</h1>
      {params.get("new") && !user.details_complete && <div className="alert success">Account created for <b>{user.org_name}</b>. One more step: add the details an inspector needs to verify you.</div>}
      <Loading state={s}>{s.data && <Body org={s.data} reload={() => { s.reload(); refresh(); }} isAdmin={user.role === "ADMIN"} />}</Loading>
    </>
  );
}

function Body({ org, reload, isAdmin }) {
  const complete = org.licence_no && org.latitude != null;
  const [editing, setEditing] = useState(!complete);
  const step = org.verification_status === "VERIFIED" ? 4 : complete ? 3 : 2;
  return (
    <div className="card">
      <Steps current={step} status={org.verification_status} />
      {org.verification_status === "VERIFIED" && <div className="alert success">Verified. Your organisation can register batches, transfer and receive stock.</div>}
      {org.verification_status === "REJECTED" && <div className="alert error">An inspector rejected these details{org.review_note ? <>: <b>“{org.review_note}”</b></> : "."} Correct them and submit again to go back into the review queue.</div>}
      {org.verification_status === "PENDING" && complete && !editing && <div className="alert warn">Submitted. Waiting for an inspector to check your licence. You can still edit the details until then.</div>}
      {!isAdmin && <div className="alert warn">Only your organisation's admin can change these details.</div>}

      {editing && isAdmin && org.verification_status !== "VERIFIED"
        ? <DetailsForm org={org} onDone={() => { setEditing(false); reload(); }} />
        : (
          <>
            <div className="grid g2" style={{ marginTop: 12 }}>
              <Info label="Organisation" value={<><b>{org.org_name}</b> · {org.org_type.replace("_", " / ")}</>} />
              <Info label="Status" value={<><Status value={org.verification_status} />{org.details_submitted_at && <span className="small muted"> · submitted {new Date(org.details_submitted_at).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" })}</span>}</>} />
              <Info label="Licence / registration no." value={<span className="mono">{org.licence_no || "—"}</span>} />
              <Info label="Contact e-mail" value={org.contact_email || "—"} />
              <Info label="Address" value={[org.address, org.city, org.state].filter(Boolean).join(", ") || "—"} />
              <Info label="Location" value={org.latitude != null ? <span className="mono">{(+org.latitude).toFixed(5)}, {(+org.longitude).toFixed(5)}</span> : "—"} />
              <Info label="Custody wallet (assigned)" value={<span className="mono small">{org.wallet_address}</span>} />
            </div>
            <div className="row" style={{ marginTop: 14 }}>
              {isAdmin && org.verification_status !== "VERIFIED" && <button className="btn secondary" onClick={() => setEditing(true)}>Edit details</button>}
              <Link className="btn" to="/dashboard">Go to dashboard</Link>
            </div>
          </>
        )}
    </div>
  );
}

const Info = ({ label, value }) => <div><div className="muted small">{label}</div><div>{value}</div></div>;

function DetailsForm({ org, onDone }) {
  const f = useForm({
    licence_no: org.licence_no || "", address: org.address || "", city: org.city || "", state: org.state || "",
    contact_email: org.contact_email || "", latitude: org.latitude ?? "", longitude: org.longitude ?? "",
  }, R);
  const [find, setFind] = useState({ busy: false, msg: "" });
  const pick = (lat, lng) => f.setValues((v) => ({ ...v, latitude: (+lat).toFixed(6), longitude: (+lng).toFixed(6) }));
  const mine = () => navigator.geolocation?.getCurrentPosition((p) => pick(p.coords.latitude, p.coords.longitude),
    () => setFind({ busy: false, msg: "Location permission denied. Click the map instead." }));
  const lookup = async () => {
    const q = [f.values.address, f.values.city, f.values.state].filter(Boolean).join(", ");
    if (!q) return;
    setFind({ busy: true, msg: "" });
    try {
      const r = await api(`/places/geocode?q=${encodeURIComponent(q)}`);
      if (r.length) { pick(r[0].lat, r[0].lng); setFind({ busy: false, msg: `Found: ${r[0].label}. Click the map to fine-tune.` }); }
      else setFind({ busy: false, msg: "Address not found. Click your location on the map." });
    } catch { setFind({ busy: false, msg: "Address search unavailable. Click your location on the map." }); }
  };
  const F = (k, label, props = {}) => <Field label={label} error={f.errors[k]}><input value={f.values[k]} onChange={f.set(k)} {...props} /></Field>;
  const center = f.values.latitude !== "" ? [+f.values.latitude, +f.values.longitude] : [12.9716, 77.5946];
  return (
    <form className="form" noValidate style={{ marginTop: 12 }}
      onSubmit={f.submit(async (v) => { await api("/auth/verification", { method: "POST", body: v }); onDone(); })}>
      {f.errors._form && <div className="alert error">{f.errors._form}</div>}
      <h3>Licence</h3>
      {F("licence_no", "Drug licence / registration no.", { placeholder: LICENCE_HINT[org.org_type]?.split("e.g. ")[1] })}
      <div className="muted small" style={{ marginTop: -6 }}>{LICENCE_HINT[org.org_type]}</div>
      <h3>Address & contact</h3>
      {F("address", "Street address", { placeholder: "Shop no., building, street, area" })}
      <div className="form-row">{F("city", "City")}{F("state", "State", { placeholder: "Karnataka" })}{F("contact_email", "Public contact e-mail", { type: "email" })}</div>
      <h3>Location on map</h3>
      <div className="row" style={{ marginBottom: 8 }}>
        <button type="button" className="btn secondary sm" onClick={mine}>📍 Use my current location</button>
        <button type="button" className="btn secondary sm" onClick={lookup} disabled={find.busy}>{find.busy ? "Searching…" : "Find address on map"}</button>
        <span className="small muted">{find.msg || "…or click the map where your premises are."}</span>
      </div>
      <div className="map" style={{ height: 300 }}>
        <MapContainer center={center} zoom={f.values.latitude !== "" ? 15 : 11} style={{ height: "100%", width: "100%" }}>
          <BaseTiles />
          <Picker lat={f.values.latitude} lng={f.values.longitude} onPick={pick} />
        </MapContainer>
      </div>
      {(f.errors.latitude || f.errors.longitude) && <div className="err">{f.errors.latitude || f.errors.longitude}</div>}
      {f.values.latitude !== "" && <div className="small muted mono">{f.values.latitude}, {f.values.longitude}</div>}
      <div className="row"><button className="btn" disabled={f.busy}>{f.busy ? "Submitting…" : "Submit for verification"}</button></div>
    </form>
  );
}
