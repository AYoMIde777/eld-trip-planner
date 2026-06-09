import { useState } from "react";
import TripForm from "./components/TripForm.jsx";
import TripSummary from "./components/TripSummary.jsx";
import RouteMap from "./components/RouteMap.jsx";
import LogSheet from "./components/LogSheet.jsx";
import { planTrip } from "./api.js";

export default function App() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (payload) => {
    setLoading(true);
    setError("");
    try {
      const result = await planTrip(payload);
      setData(result);
    } catch (e) {
      setError(e.message);
      setData(null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app">
      <header className="masthead">
        <div className="badge">ELD</div>
        <div>
          <p className="eyebrow">Hours of Service · Route &amp; Logs</p>
          <h1>Dispatch Trip Planner</h1>
          <p>Plan a property-carrying run and auto-draw FMCSA daily log sheets.</p>
        </div>
      </header>

      <div className="grid">
        <TripForm onSubmit={handleSubmit} loading={loading} />

        <main>
          {error && <div className="error">{error}</div>}

          {!data && !error && (
            <div className="placeholder">
              <div className="big">No trip planned yet</div>
              Enter a current location, pickup, dropoff and your cycle hours,
              then I&rsquo;ll map the route, place required stops, and fill out
              every daily log sheet for the run.
            </div>
          )}

          {data && (
            <>
              <TripSummary data={data} />

              <div className="section-title">Route &amp; required stops</div>
              <RouteMap data={data} />

              <div className="section-title">Daily log sheets ({data.days.length})</div>
             {data.days.map((day, i) => (
                <LogSheet key={day.date + i} day={day} index={i} data={data} />
              ))}
            </>
          )}

          </main>
      </div>
    </div>
  );
}
