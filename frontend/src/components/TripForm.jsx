import { useState } from "react";

const EXAMPLE = {
  current_location: "Dallas, TX",
  pickup_location: "Oklahoma City, OK",
  dropoff_location: "Denver, CO",
  current_cycle_used: "14",
};

export default function TripForm({ onSubmit, loading }) {
  const [form, setForm] = useState({
    current_location: "",
    pickup_location: "",
    dropoff_location: "",
    current_cycle_used: "",
  });

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = (e) => {
    e.preventDefault();
    onSubmit({
      current_location: form.current_location.trim(),
      pickup_location: form.pickup_location.trim(),
      dropoff_location: form.dropoff_location.trim(),
      current_cycle_used: parseFloat(form.current_cycle_used || "0"),
    });
  };

  return (
    <form className="panel sticky" onSubmit={submit}>
      <h2>Trip Details</h2>

      <div className="field">
        <label>Current location</label>
        <input value={form.current_location} onChange={set("current_location")}
          placeholder="City, State or address" required />
      </div>
      <div className="field">
        <label>Pickup location</label>
        <input value={form.pickup_location} onChange={set("pickup_location")}
          placeholder="Where you load up" required />
      </div>
      <div className="field">
        <label>Dropoff location</label>
        <input value={form.dropoff_location} onChange={set("dropoff_location")}
          placeholder="Final delivery" required />
      </div>
      <div className="field">
        <label>Current cycle used <span className="hint">(HRS / 70)</span></label>
        <input type="number" min="0" max="70" step="0.5"
          value={form.current_cycle_used} onChange={set("current_cycle_used")}
          placeholder="0" required />
      </div>

      <button className="btn" type="submit" disabled={loading}>
        {loading ? <><span className="spinner" />Planning…</> : "Plan trip & draw logs"}
      </button>

      <button type="button" className="chip" style={{ marginTop: 12, cursor: "pointer", background: "transparent" }}
        onClick={() => setForm(EXAMPLE)} disabled={loading}>
        Load example: Dallas → OKC → Denver
      </button>

      <ul className="assumptions">
        <li>Property-carrying driver, <code>70hr / 8-day</code></li>
        <li>No adverse driving conditions</li>
        <li>Fuel every <code>1,000 mi</code>, <code>1 hr</code> at pickup &amp; dropoff</li>
        <li>Average speed <code>55 mph</code></li>
      </ul>
    </form>
  );
}
