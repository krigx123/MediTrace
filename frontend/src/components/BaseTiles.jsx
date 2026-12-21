import { TileLayer } from "react-leaflet";

// Background map tiles come through our own server (/api/places/tiles), which fetches them from
// OpenStreetMap with a proper User-Agent and caches them. Loading tile.openstreetmap.org straight from
// the browser fails with "Access blocked" in browsers that strip the Referer header (e.g. Brave).
const URL = import.meta.env.VITE_TILE_URL || "/api/places/tiles/{z}/{x}/{y}.png";

export default function BaseTiles() {
  return (
    <TileLayer url={URL} maxZoom={19}
      attribution='&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap</a> contributors' />
  );
}
