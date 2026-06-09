export default function TripSummary({ data }) {
  const s = data.summary;
  return (
    <>
      <div className="stats">
        <div className="stat">
          <div className="k">Total distance</div>
          <div className="v">{s.total_miles}<small>mi</small></div>
        </div>
        <div className="stat">
          <div className="k">Driving time</div>
          <div className="v">{s.total_drive_hours}<small>h</small></div>
        </div>
        <div className="stat">
          <div className="k">Trip duration</div>
          <div className="v">{(s.total_elapsed_hours / 24).toFixed(1)}<small>days</small></div>
        </div>
        <div className="stat">
          <div className="k">Log sheets</div>
          <div className="v">{data.days.length}</div>
        </div>
      </div>

      <div className="chips">
        <span className="chip ok">70hr / 8-day · {data.inputs.current_cycle_used}h used at start</span>
        <span className="chip">{s.fuel_stops} fuel stop{s.fuel_stops === 1 ? "" : "s"}</span>
        <span className="chip">{s.ten_hour_rests} ten-hour rest{s.ten_hour_rests === 1 ? "" : "s"}</span>
        <span className="chip">{s.thirty_min_breaks} thirty-min break{s.thirty_min_breaks === 1 ? "" : "s"}</span>
        {s.thirty_four_hour_restarts > 0 && (
          <span className="chip">{s.thirty_four_hour_restarts} · 34-hr restart</span>
        )}
      </div>
    </>
  );
}
