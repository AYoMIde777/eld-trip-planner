const API_BASE = import.meta.env.VITE_API_BASE || "";

export async function planTrip(payload) {
  const res = await fetch(`${API_BASE}/api/plan/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Couldn't plan this trip. Check the locations and try again.");
  }
  return data;
}
