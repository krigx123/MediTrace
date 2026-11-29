import L from "leaflet";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import { Loading, useApi } from "../components/ui";

const COLORS = { MANUFACTURER: "#7a5af8", DISTRIBUTOR: "#175cd3", PHARMACY: "#0f766e", NGO_CLINIC: "#dc6803" };

export default function MapPage() {
  const s = useApi("/orgs/map");
  return (
    <>
      <h1>Network map</h1>
      <p className="muted">Verified organisations from the MongoDB <span className="mono">organization_geo</span> collection (GeoJSON points, 2dsphere index).</p>
      <div className="row" style={{ marginBottom: 10 }}>
        {Object.entries(COLORS).map(([k, c]) => <span key={k} className="small"><span className="status-dot" style={{ background: c }} />{k.replace("_", " / ")}</span>)}
      </div>
      <Loading state={s}>
        <div className="map">
          <MapContainer center={[12.97, 77.6]} zoom={11} style={{ height: "100%", width: "100%" }}>
            <TileLayer attribution="&copy; OpenStreetMap contributors" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            {(s.data || []).map((o) => (
              <CircleMarker key={o.org_id} center={[o.location.coordinates[1], o.location.coordinates[0]]} radius={10}
                pathOptions={{ color: "white", weight: 2, fillColor: COLORS[o.org_type], fillOpacity: 0.95 }}>
                <Popup><b>{o.name}</b><br />{o.org_type.replace("_", " / ")}<br />{o.city}</Popup>
              </CircleMarker>
            ))}
          </MapContainer>
        </div>
      </Loading>
    </>
  );
}
void L;
