"use client";

import "leaflet/dist/leaflet.css";
import { useEffect } from "react";
import { CircleMarker, MapContainer, TileLayer, Tooltip, useMap } from "react-leaflet";
import { SosRequest, urgencyColor } from "@/lib/api";

function FlyTo({ target }: { target: SosRequest | null }) {
  const map = useMap();
  useEffect(() => {
    if (target && target.latitude != null && target.longitude != null) {
      map.flyTo([target.latitude, target.longitude], Math.max(map.getZoom(), 13), { duration: 0.6 });
    }
  }, [target, map]);
  return null;
}

export default function RequestMap({
  items,
  selectedId,
  onSelect,
}: {
  items: SosRequest[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const located = items.filter((i) => i.latitude != null && i.longitude != null);
  const selected = items.find((i) => i.message_id === selectedId) || null;
  // Bangladesh centre as the default view
  const center: [number, number] = located.length ? [located[0].latitude as number, located[0].longitude as number] : [23.8, 90.4];

  return (
    <MapContainer center={center} zoom={located.length ? 11 : 7} style={{ height: "100%", width: "100%" }} scrollWheelZoom>
      <TileLayer attribution="&copy; OpenStreetMap contributors" url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" />
      <FlyTo target={selected} />
      {located.map((r) => (
        <CircleMarker
          key={r.message_id}
          center={[r.latitude as number, r.longitude as number]}
          radius={r.message_id === selectedId ? 13 : 9}
          pathOptions={{
            color: r.message_id === selectedId ? "#14212b" : "#ffffff",
            weight: r.message_id === selectedId ? 3 : 2,
            fillColor: urgencyColor(r.urgency),
            fillOpacity: r.status === "RESOLVED" ? 0.35 : 0.9,
          }}
          eventHandlers={{ click: () => onSelect(r.message_id) }}
        >
          <Tooltip>
            {r.urgency || "Unclassified"} / {r.category || "-"}
          </Tooltip>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}
