import { MapContainer, TileLayer, Polyline, Marker, Popup, useMap } from "react-leaflet";
import L from "leaflet";
import { useEffect } from "react";

const STOP_STYLE = {
  pickup: { color: "#36BB84", icon: "P" },
  dropoff: { color: "#E8615B", icon: "D" },
  fuel: { color: "#F6A609", icon: "⛽" },
  rest: { color: "#4FA8E0", icon: "🛌" },
  restart: { color: "#9B7BE0", icon: "↺" },
  break: { color: "#C9BFA7", icon: "☕" },
};

function pin(color, icon) {
  return L.divIcon({
    className: "",
    html: `<div class="pin" style="background:${color}"><span>${icon}</span></div>`,
    iconSize: [26, 26],
    iconAnchor: [13, 24],
    popupAnchor: [0, -22],
  });
}

function FitBounds({ coords }) {
  const map = useMap();
  useEffect(() => {
    if (coords.length) {
      map.fitBounds(coords, { padding: [40, 40] });
    }
  }, [coords, map]);
  return null;
}

export default function RouteMap({ data }) {
  // Convert [lng, lat] -> [lat, lng] for Leaflet.
  const line = data.route.coordinates.map(([lng, lat]) => [lat, lng]);
  const { current, pickup, dropoff } = data.inputs;

  const endpoints = [
    { ...current, type: "current", style: { color: "#E9F0F6", icon: "•" } },
    { ...pickup, type: "pickup", style: STOP_STYLE.pickup },
    { ...dropoff, type: "dropoff", style: STOP_STYLE.dropoff },
  ];

  return (
    <>
      <div className="map-wrap">
        <MapContainer center={[39.5, -98.35]} zoom={4} style={{ height: "100%", width: "100%" }} scrollWheelZoom>
          <TileLayer
            attribution='&copy; OpenStreetMap contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <Polyline positions={line} pathOptions={{ color: "#F6A609", weight: 4, opacity: 0.9 }} />

          {endpoints.map((p, i) => (
            <Marker key={`ep-${i}`} position={[p.lat, p.lng]} icon={pin(p.style.color, p.style.icon)}>
              <Popup><b>{p.type.toUpperCase()}</b><br />{p.label}</Popup>
            </Marker>
          ))}

          {data.stops
            .filter((s) => s.type !== "pickup" && s.type !== "dropoff")
            .map((s, i) => {
              const st = STOP_STYLE[s.type] || STOP_STYLE.break;
              return (
                <Marker key={`st-${i}`} position={[s.lat, s.lng]} icon={pin(st.color, st.icon)}>
                  <Popup>
                    <b>{s.label}</b><br />
                    {s.city ? <>{s.city}<br /></> : null}
                    ~{s.cum_miles} mi in · {s.duration_hours} h
                  </Popup>
                </Marker>
              );
            })}

          <FitBounds coords={line} />
        </MapContainer>
      </div>

      <div className="legend">
        <span><i style={{ background: "#F6A609" }} />Route ({data.route.leg1_miles + data.route.leg2_miles} mi)</span>
        <span><i style={{ background: STOP_STYLE.fuel.color }} />Fuel</span>
        <span><i style={{ background: STOP_STYLE.rest.color }} />10-hr rest</span>
        <span><i style={{ background: STOP_STYLE.break.color }} />30-min break</span>
        <span><i style={{ background: STOP_STYLE.restart.color }} />34-hr restart</span>
      </div>
    </>
  );
}