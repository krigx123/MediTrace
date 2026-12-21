import L from "leaflet";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Circle, CircleMarker, MapContainer, Marker, Popup, Tooltip, useMap, useMapEvents } from "react-leaflet";
import BaseTiles from "../components/BaseTiles";
import { api, fmtDateTime } from "../api";

const CAT = {
  hospital: { label: "Hospitals", color: "#d92d20", icon: "H" },
  clinic: { label: "Clinics & doctors", color: "#7a5af8", icon: "+" },
  pharmacy: { label: "Pharmacies & chemists", color: "#0f766e", icon: "℞" },
  lab: { label: "Labs & blood banks", color: "#c11574", icon: "◉" },
  ngo: { label: "NGOs & seva trusts", color: "#dc6803", icon: "♥" },
};
const ORG_COLORS = { MANUFACTURER: "#7a5af8", DISTRIBUTOR: "#175cd3", PHARMACY: "#0f766e", NGO_CLINIC: "#dc6803" };
const DEFAULT = { lat: 12.9716, lng: 77.5946, label: "Bengaluru (default)" };
const RADII = [1, 2, 3, 5, 8, 10];

const orgIcon = (type) => L.divIcon({
  className: "", iconSize: [26, 26], iconAnchor: [13, 13],
  html: `<div class="mt-org-pin" style="background:${ORG_COLORS[type] || "#0f766e"}">✚</div>`,
});
const youIcon = L.divIcon({ className: "", iconSize: [22, 22], iconAnchor: [11, 11], html: '<div class="you-pin"></div>' });

function Controller({ origin, radius, focus, onMoved }) {
  const map = useMap();
  useEffect(() => {
    const zoom = radius <= 1 ? 15 : radius <= 2 ? 14 : radius <= 5 ? 13 : 12;
    map.setView([origin.lat, origin.lng], zoom);
  }, [origin, radius, map]);
  useEffect(() => { if (focus) map.flyTo([focus.lat, focus.lng], Math.max(map.getZoom(), 16), { duration: 0.6 }); }, [focus, map]);
  useMapEvents({ moveend: () => onMoved(map.getCenter()) });
  return null;
}

export default function MapPage() {
  const [origin, setOrigin] = useState(null);
  const [radius, setRadius] = useState(3);
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [geoMsg, setGeoMsg] = useState("Finding your location…");
  const [show, setShow] = useState({ hospital: true, clinic: true, pharmacy: true, lab: true, ngo: true, orgs: true });
  const [q, setQ] = useState("");
  const [suggest, setSuggest] = useState([]);
  const [filter, setFilter] = useState("");
  const [focus, setFocus] = useState(null);
  const [moved, setMoved] = useState(null);
  const markers = useRef({});

  // 1. Start from the user's own location (falls back to Bengaluru if permission is denied)
  const locate = useCallback(() => {
    if (!navigator.geolocation) { setOrigin(DEFAULT); setGeoMsg("Location not available in this browser; showing Bengaluru."); return; }
    setGeoMsg("Finding your location…");
    navigator.geolocation.getCurrentPosition(
      (p) => { setOrigin({ lat: p.coords.latitude, lng: p.coords.longitude, label: "Your location", accuracy: p.coords.accuracy }); setGeoMsg(""); },
      () => { setOrigin((o) => o || DEFAULT); setGeoMsg("Location permission denied; showing Bengaluru. Search a place or click “Search this area”."); },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 });
  }, []);
  useEffect(() => { locate(); }, [locate]);

  // 2. Fetch real places around the origin (server fetches from OpenStreetMap and caches in MongoDB)
  const load = useCallback(async (o, r, refresh = false) => {
    setBusy(true); setErr("");
    try {
      setData(await api(`/places/nearby?lat=${o.lat.toFixed(6)}&lng=${o.lng.toFixed(6)}&radius_km=${r}${refresh ? "&refresh=1" : ""}`));
    } catch (e) { setErr(e.message); }
    finally { setBusy(false); setMoved(null); }
  }, []);
  useEffect(() => { if (origin) load(origin, radius); }, [origin, radius, load]);
  // Saved places are shown at once while the server refreshes the area; reload quietly afterwards.
  const polls = useRef(0);
  useEffect(() => { polls.current = 0; }, [origin, radius]);
  useEffect(() => {
    if (!data?.refreshing || polls.current >= 3 || !origin) return undefined;
    const t = setTimeout(async () => {
      polls.current += 1;
      try { setData(await api(`/places/nearby?lat=${origin.lat.toFixed(6)}&lng=${origin.lng.toFixed(6)}&radius_km=${radius}`)); } catch { /* keep what we have */ }
    }, 15000);
    return () => clearTimeout(t);
  }, [data, origin, radius]);

  // 3. Search any location (Nominatim)
  useEffect(() => {
    if (q.trim().length < 3) { setSuggest([]); return undefined; }
    const t = setTimeout(async () => { try { setSuggest(await api(`/places/geocode?q=${encodeURIComponent(q)}`)); } catch { setSuggest([]); } }, 450);
    return () => clearTimeout(t);
  }, [q]);
  const go = (s) => { setOrigin({ lat: s.lat, lng: s.lng, label: s.label.split(",").slice(0, 2).join(",") }); setSuggest([]); setQ(""); };

  const places = useMemo(() => (data?.places || []).filter((p) => show[p.category]
    && (!filter || `${p.name} ${p.address || ""}`.toLowerCase().includes(filter.toLowerCase()))), [data, show, filter]);
  const focusOn = (p) => { setFocus({ lat: p.lat, lng: p.lng, t: Date.now() }); setTimeout(() => markers.current[p.osm_id || `org${p.org_id}`]?.openPopup(), 650); };

  return (
    <>
      <h1>Network map</h1>
      <p className="muted">Real hospitals, clinics, pharmacies, labs and NGOs near you, fetched live from OpenStreetMap, alongside verified MediTrace organisations.</p>

      <div className="card map-toolbar">
        <div className="map-search">
          <input placeholder="Search any place: area, city, landmark…" value={q} onChange={(e) => setQ(e.target.value)} />
          {suggest.length > 0 && (
            <div className="suggest">{suggest.map((s) => <button key={`${s.lat},${s.lng}`} onClick={() => go(s)}>{s.label}</button>)}</div>
          )}
        </div>
        <button className="btn secondary" onClick={locate}>📍 My location</button>
        <label className="small muted">Radius{" "}
          <select value={radius} onChange={(e) => setRadius(+e.target.value)}>{RADII.map((r) => <option key={r} value={r}>{r} km</option>)}</select>
        </label>
        {moved && <button className="btn sm" onClick={() => setOrigin({ lat: moved.lat, lng: moved.lng, label: "Map centre" })}>Search this area</button>}
        {origin && <button className="btn secondary sm" disabled={busy} onClick={() => load(origin, radius, true)} title="Fetch fresh data from OpenStreetMap">↻ Refresh</button>}
      </div>

      <div className="chips">
        {Object.entries(CAT).map(([k, c]) => (
          <button key={k} className={`chip ${show[k] ? "on" : ""}`} style={{ "--c": c.color }} onClick={() => setShow((s) => ({ ...s, [k]: !s[k] }))}>
            <span className="dot" />{c.label}<b>{data?.counts?.[k] ?? "–"}</b>
          </button>
        ))}
        <button className={`chip ${show.orgs ? "on" : ""}`} style={{ "--c": "#175cd3" }} onClick={() => setShow((s) => ({ ...s, orgs: !s.orgs }))}>
          <span className="dot sq" />MediTrace network<b>{data?.orgs?.length ?? "–"}</b>
        </button>
      </div>

      {geoMsg && <div className="alert info" style={{ marginBottom: 10 }}>{geoMsg}</div>}
      {err && <div className="alert error">{err}</div>}
      {data?.stale && data.refreshing && (
        <div className="alert info"><span className="spinner" /> Showing the <b>{data.places.length} real places saved</b> for this area while fresh data is fetched from OpenStreetMap in the background.</div>
      )}
      {data?.stale && !data.refreshing && (data.places.length
        ? <div className="alert info">OpenStreetMap's public servers are busy right now, so the map shows the <b>{data.places.length} real places saved</b> for this area in MongoDB. Press ↻ Refresh in a couple of minutes for live data.{data.error && <span className="small muted"> ({data.error})</span>}</div>
        : <div className="alert warn">OpenStreetMap's public servers are busy and nothing is saved for this area yet. Press ↻ Refresh in a couple of minutes.{data.error && <span className="small muted"> ({data.error})</span>}</div>)}
      <div className="map-layout">
        <div className="map big">
          {busy && <div className="map-busy"><span className="spinner" /> Fetching real places from OpenStreetMap…</div>}
          {origin && (
            <MapContainer center={[origin.lat, origin.lng]} zoom={13} style={{ height: "100%", width: "100%" }}>
              <BaseTiles />
              <Controller origin={origin} radius={radius} focus={focus} onMoved={(c) => {
                if (Math.abs(c.lat - origin.lat) + Math.abs(c.lng - origin.lng) > 0.004) setMoved(c);
              }} />
              <Circle center={[origin.lat, origin.lng]} radius={radius * 1000} pathOptions={{ color: "#175cd3", weight: 1.5, fillOpacity: 0.04, dashArray: "6 6" }} />
              <Marker position={[origin.lat, origin.lng]} icon={youIcon}><Tooltip direction="top" offset={[0, -10]}>{origin.label}</Tooltip></Marker>
              {places.map((p) => (
                <CircleMarker key={p.osm_id} center={[p.lat, p.lng]} radius={7} ref={(m) => { markers.current[p.osm_id] = m; }}
                  pathOptions={{ color: "white", weight: 1.5, fillColor: CAT[p.category].color, fillOpacity: 0.95 }}>
                  <Popup><PlacePopup p={p} /></Popup>
                </CircleMarker>
              ))}
              {show.orgs && (data?.orgs || []).map((o) => (
                <Marker key={o.org_id} position={[o.lat, o.lng]} icon={orgIcon(o.org_type)} ref={(m) => { markers.current[`org${o.org_id}`] = m; }}>
                  <Popup><b>{o.name}</b><br /><span className="small">MediTrace · {o.org_type.replace("_", " / ")} · verified</span><br /><span className="small">{o.distance_km} km away</span></Popup>
                </Marker>
              ))}
            </MapContainer>
          )}
        </div>

        <div className="card place-list">
          <div className="row" style={{ justifyContent: "space-between" }}>
            <b>{places.length} places</b>
            <span className="small muted">nearest first</span>
          </div>
          <input placeholder="Filter by name or street…" value={filter} onChange={(e) => setFilter(e.target.value)} style={{ margin: "8px 0" }} />
          <div className="place-scroll">
            {show.orgs && (data?.orgs || []).map((o) => (
              <button key={`o${o.org_id}`} className="place" onClick={() => focusOn(o)}>
                <span className="pin sq" style={{ background: ORG_COLORS[o.org_type] }}>✚</span>
                <span className="place-main"><b>{o.name}</b><span className="small muted">MediTrace {o.org_type.replace("_", " / ").toLowerCase()}</span></span>
                <span className="small">{o.distance_km} km</span>
              </button>
            ))}
            {places.map((p) => (
              <button key={p.osm_id} className="place" onClick={() => focusOn(p)}>
                <span className="pin" style={{ background: CAT[p.category].color }}>{CAT[p.category].icon}</span>
                <span className="place-main"><b>{p.name}</b><span className="small muted">{p.address || pretty(p.kind)}</span></span>
                <span className="small">{p.distance_km} km</span>
              </button>
            ))}
            {!busy && data && places.length === 0 && <div className="muted small">Nothing found. Try a bigger radius or turn on more categories.</div>}
          </div>
          {data && (
            <div className="small muted" style={{ marginTop: 8 }}>
              Data © OpenStreetMap contributors · {data.source === "cache" ? "served from MongoDB cache" : data.source === "stored" ? "saved copy in MongoDB" : `live from ${data.source}`}
              {data.fetched_at && <> · fetched {fmtDateTime(data.fetched_at)}</>}
            </div>
          )}
        </div>
      </div>
    </>
  );
}

const pretty = (k) => (k ? k.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase()) : "");

function PlacePopup({ p }) {
  const dir = `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lng}`;
  return (
    <div style={{ minWidth: 200 }}>
      <b>{p.name}</b>
      <div className="small" style={{ color: CAT[p.category].color, fontWeight: 600 }}>{pretty(p.kind)}{p.emergency === "yes" ? " · 24×7 emergency" : ""}</div>
      {p.address && <div className="small">{p.address}</div>}
      {p.speciality && <div className="small">Speciality: {pretty(p.speciality)}</div>}
      {p.opening_hours && <div className="small">Hours: {p.opening_hours}</div>}
      {p.phone && <div className="small">☎ <a href={`tel:${p.phone.split(";")[0]}`}>{p.phone.split(";")[0]}</a></div>}
      {p.website && <div className="small"><a href={p.website} target="_blank" rel="noreferrer">Website ↗</a></div>}
      <div className="small" style={{ marginTop: 4 }}>{p.distance_km} km away · <a href={dir} target="_blank" rel="noreferrer">Directions ↗</a> · <a href={`https://www.openstreetmap.org/${p.osm_id}`} target="_blank" rel="noreferrer">OSM ↗</a></div>
    </div>
  );
}
