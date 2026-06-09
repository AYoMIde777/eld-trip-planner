/* One FMCSA-style Driver's Daily Log, drawn to match the official paper form.
   - The duty line is continuous across all 24 hours (uncovered time = Off Duty).
   - Every duty-status change drops a "bracket" below the grid with the
     location (City, ST) and the activity, like the official completed log. */

const GRID_X0 = 122;          // wide enough that "4. On Duty (Not Driving)" never clips
const GRID_X1 = 858;
const GRID_W = GRID_X1 - GRID_X0;
const TOP = 30;
const ROW_H = 26;
const HOUR_W = GRID_W / 24;
const TOTAL_X = 905;

const ROWS = [
  { key: "off_duty", label: "1. Off Duty" },
  { key: "sleeper_berth", label: "2. Sleeper Berth" },
  { key: "driving", label: "3. Driving" },
  { key: "on_duty", label: "4. On Duty (Not Driving)" },
];

const rowCenter = (i) => TOP + i * ROW_H + ROW_H / 2;
const rowIndex = (key) => ROWS.findIndex((r) => r.key === key);
const xAt = (min) => GRID_X0 + (min / 1440) * GRID_W;
const hourLabel = (h) => (h === 0 || h === 24 ? "Midnight" : h === 12 ? "Noon" : String(h));

function fmtParts(iso) {
  const d = new Date(iso + "T00:00:00");
  return {
    mm: String(d.getMonth() + 1).padStart(2, "0"),
    dd: String(d.getDate()).padStart(2, "0"),
    yyyy: d.getFullYear(),
    long: d.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", year: "numeric" }),
  };
}

// Short activity wording shown under each bracket.
function activityOf(seg) {
  const l = seg.label || "";
  if (seg.status === "driving") return "Start / pre-trip";
  if (l === "Pickup") return "Pickup (1 hr)";
  if (l === "Drop-off") return "Drop-off (1 hr)";
  if (l === "Fuel stop") return "Fuel";
  if (l === "30-minute break") return "30 min break";
  if (l.startsWith("10-hour rest")) return "10 hr break";
  if (l.startsWith("34-hour restart")) return "34 hr restart";
  return l;
}

// Fill every uncovered minute with Off Duty -> continuous line.
function buildContinuous(rows) {
  const sorted = [...rows].sort((a, b) => a.start_min - b.start_min);
  const filled = [];
  let cursor = 0;
  for (const r of sorted) {
    if (r.start_min > cursor) filled.push({ status: "off_duty", start_min: cursor, end_min: r.start_min });
    filled.push({ ...r });
    cursor = Math.max(cursor, r.end_min);
  }
  if (cursor < 1440) filled.push({ status: "off_duty", start_min: cursor, end_min: 1440 });
  return filled;
}

export default function LogSheet({ day, index, data }) {
  const avgSpeed = data.assumptions.avg_speed_mph;
  const segs = buildContinuous(day.rows);
  const bottom = TOP + ROWS.length * ROW_H;

  const totals = { off_duty: 0, sleeper_berth: 0, driving: 0, on_duty: 0 };
  segs.forEach((s) => (totals[s.status] += (s.end_min - s.start_min) / 60));
  const milesToday = Math.round(totals.driving * avgSpeed);
  const grandTotal = Object.values(totals).reduce((a, b) => a + b, 0);

  // Duty line: horizontal run per segment + vertical riser at each change.
  const lines = [];
  segs.forEach((seg, i) => {
    const y = rowCenter(rowIndex(seg.status));
    lines.push(<line key={`h${i}`} x1={xAt(seg.start_min)} y1={y} x2={xAt(seg.end_min)} y2={y} stroke="#16334F" strokeWidth="2.2" />);
    if (i > 0 && segs[i - 1].status !== seg.status) {
      lines.push(<line key={`v${i}`} x1={xAt(seg.start_min)} y1={rowCenter(rowIndex(segs[i - 1].status))} x2={xAt(seg.start_min)} y2={y} stroke="#16334F" strokeWidth="2.2" />);
    }
  });

  // Brackets: any segment that carries a location marks a duty-status change.
  const brackets = segs
    .filter((s) => s.location)
    .map((s, i) => {
      const x = xAt(s.start_min);
      return (
        <g key={`bk${i}`}>
          <line x1={x} y1={bottom} x2={x} y2={bottom + 16} stroke="#16334F" strokeWidth="1" />
          <line x1={x} y1={bottom + 16} x2={x + 6} y2={bottom + 16} stroke="#16334F" strokeWidth="1" />
          <g transform={`translate(${x + 7}, ${bottom + 18}) rotate(58)`}>
            <text x="0" y="0" fontSize="8.5" fill="#16334F" fontWeight="600" fontFamily="JetBrains Mono">{s.location}</text>
            <text x="0" y="10" fontSize="7.5" fill="#41607a" fontFamily="JetBrains Mono">{activityOf(s)}</text>
          </g>
        </g>
      );
    });

  const date = fmtParts(day.date);

  return (
    <div className="logsheet">
      <div className="ls-top">
        <div className="ls-titleblock">
          <div className="ls-title">Driver&rsquo;s Daily Log</div>
          <div className="ls-paren">(24 hours)</div>
        </div>
        <div className="ls-datebox">
          <span>{date.mm}</span>/<span>{date.dd}</span>/<span>{date.yyyy}</span>
          <div className="ls-mini">month / day / year</div>
        </div>
        <div className="ls-fine">
          Original — File at home terminal.<br />
          Duplicate — Driver retains 8 days.
        </div>
      </div>

      <div className="ls-fields">
        <div className="ls-field grow">
          <div className="ls-val">{data.inputs.current.city || data.inputs.current.label}</div>
          <div className="ls-mini">From</div>
        </div>
        <div className="ls-field grow">
          <div className="ls-val">{data.inputs.dropoff.city || data.inputs.dropoff.label}</div>
          <div className="ls-mini">To</div>
        </div>
        <div className="ls-field">
          <div className="ls-val">{milesToday}</div>
          <div className="ls-mini">Total Miles Driving Today</div>
        </div>
        <div className="ls-field">
          <div className="ls-val muted">Day {index + 1} of {data.days.length}</div>
          <div className="ls-mini">{date.long}</div>
        </div>
      </div>

      <svg viewBox="0 0 940 250" role="img" aria-label={`Duty status grid for ${day.date}`}>
        <rect x={GRID_X0} y={TOP} width={GRID_W} height={ROWS.length * ROW_H} fill="#FBF8F0" stroke="#16334F" />

        {Array.from({ length: 25 }, (_, h) => {
          const x = GRID_X0 + h * HOUR_W;
          return (
            <g key={`hr${h}`}>
              <text x={x} y={TOP - 7} textAnchor="middle" fontSize="7.5" fill="#16334F" fontFamily="JetBrains Mono">{hourLabel(h)}</text>
              <line x1={x} y1={TOP} x2={x} y2={bottom} stroke="#16334F" strokeWidth={h % 6 === 0 ? 0.9 : 0.45} />
            </g>
          );
        })}

        {Array.from({ length: 24 }, (_, h) =>
          [1, 2, 3].map((q) =>
            ROWS.map((_, ri) => {
              const x = GRID_X0 + h * HOUR_W + (q * HOUR_W) / 4;
              const yTop = TOP + ri * ROW_H;
              const len = q === 2 ? 7 : 4;
              return <line key={`q${h}-${q}-${ri}`} x1={x} y1={yTop} x2={x} y2={yTop + len} stroke="#8aa0a8" strokeWidth="0.4" />;
            })
          )
        )}

        {ROWS.map((r, i) => (
          <g key={r.key}>
            <line x1={GRID_X0} y1={TOP + (i + 1) * ROW_H} x2={GRID_X1} y2={TOP + (i + 1) * ROW_H} stroke="#16334F" strokeWidth="0.6" />
            <text x={GRID_X0 - 6} y={rowCenter(i) + 3} textAnchor="end" fontSize="8" fill="#16334F" fontWeight="600">{r.label}</text>
            <text x={TOTAL_X} y={rowCenter(i) + 4} textAnchor="middle" fontSize="12" fontWeight="700" fill="#16334F" fontFamily="JetBrains Mono">{totals[r.key].toFixed(2)}</text>
          </g>
        ))}
        <text x={TOTAL_X} y={TOP - 7} textAnchor="middle" fontSize="7" fill="#16334F" fontFamily="JetBrains Mono">TOTAL HRS</text>
        <line x1={TOTAL_X - 26} y1={bottom + 4} x2={TOTAL_X + 26} y2={bottom + 4} stroke="#16334F" strokeWidth="0.6" />
        <text x={TOTAL_X} y={bottom + 16} textAnchor="middle" fontSize="11" fontWeight="700" fill="#16334F" fontFamily="JetBrains Mono">={grandTotal.toFixed(0)}</text>

        {lines}
        {brackets}
      </svg>

      <div className="remarks">
        <b>Remarks</b>
        <div>Each duty-status change is bracketed above with its location. Local time, home terminal.</div>
      </div>
    </div>
  );
}