"""
Hours-of-Service (HOS) trip-planning engine.

Property-carrying driver, 70hr/8-day cycle, no adverse driving conditions
(per the assessment assumptions). Pure Python, no Django imports, so it stays
unit-testable on its own.

Rules encoded (FMCSA 49 CFR Part 395):
  * 11-hour driving limit and 14-hour on-duty window, reset only by 10
    consecutive hours off duty / sleeper berth.
  * 30-minute break required after 8 cumulative hours of driving; any
    non-driving period of >= 30 min satisfies it.
  * 70-hour / 8-day cycle, seeded by the driver's "current cycle used" hours.
  * 34-hour restart inserted automatically when the cycle would block driving.

Assumptions (configurable, not fixed by the rule/brief):
  * 55 mph average speed.
  * Fuel stop every 1,000 miles, 0.5 h on-duty each.
  * 1 hour on-duty for pickup and for drop-off.

All durations are HOURS; offsets are hours since trip start.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import List


class Duty(str, Enum):
    OFF = "off_duty"
    SB = "sleeper_berth"
    DRIVE = "driving"
    ON = "on_duty"


@dataclass
class Config:
    max_drive: float = 11.0
    max_window: float = 14.0
    drive_before_break: float = 8.0
    break_duration: float = 0.5
    reset_off: float = 10.0
    cycle_limit: float = 70.0
    restart: float = 34.0
    # assumptions
    avg_speed: float = 55.0
    fuel_interval: float = 1000.0
    fuel_duration: float = 0.5
    pickup_dropoff: float = 1.0


@dataclass
class Segment:
    status: Duty
    start_h: float
    end_h: float
    label: str = ""
    miles: float = 0.0          # distance driven during this segment
    cum_miles: float = 0.0      # total driven miles at the START of this segment
    location: str = ""          # "City, ST" where this segment begins (set by the view)

    @property
    def dur(self) -> float:
        return self.end_h - self.start_h

    def to_dict(self) -> dict:
        return {
            "status": self.status.value,
            "start_h": round(self.start_h, 3),
            "end_h": round(self.end_h, 3),
            "hours": round(self.dur, 3),
            "label": self.label,
            "miles": round(self.miles, 1),
            "cum_miles": round(self.cum_miles, 1),
            "location": self.location,
        }


class TripPlanner:
    def __init__(self, cfg: Config | None = None):
        self.cfg = cfg or Config()
        self.t = 0.0
        self.cycle = 0.0
        self.drive_since_reset = 0.0
        self.drive_since_break = 0.0
        self.window_start = 0.0
        self.miles_since_fuel = 0.0
        self.total_miles = 0.0
        self.segs: List[Segment] = []

    def _add(self, status: Duty, dur: float, label: str = "", miles: float = 0.0):
        if dur <= 1e-9:
            return
        self.segs.append(
            Segment(status, self.t, self.t + dur, label, miles, self.total_miles)
        )
        self.t += dur

    def _take_reset(self):
        self._add(Duty.SB, self.cfg.reset_off, "10-hour rest (resets 11 & 14 hr clocks)")
        self.drive_since_reset = 0.0
        self.drive_since_break = 0.0
        self.window_start = self.t

    def _take_restart(self):
        self._add(Duty.OFF, self.cfg.restart, "34-hour restart (resets 70-hr cycle)")
        self.cycle = 0.0
        self.drive_since_reset = 0.0
        self.drive_since_break = 0.0
        self.window_start = self.t

    def _take_break(self):
        self._add(Duty.OFF, self.cfg.break_duration, "30-minute break")
        self.drive_since_break = 0.0

    def _take_fuel(self):
        self._add(Duty.ON, self.cfg.fuel_duration, "Fuel stop")
        self.cycle += self.cfg.fuel_duration
        self.miles_since_fuel = 0.0
        self.drive_since_break = 0.0

    def _on_duty_task(self, dur: float, label: str):
        self._add(Duty.ON, dur, label)
        self.cycle += dur
        self.drive_since_break = 0.0

    def _drive_leg(self, miles: float, label: str):
        cfg = self.cfg
        remaining = miles
        while remaining > 1e-6:
            window_left = cfg.max_window - (self.t - self.window_start)
            drive_left = cfg.max_drive - self.drive_since_reset
            cycle_left = cfg.cycle_limit - self.cycle

            if cycle_left <= 1e-6:
                self._take_restart()
                continue
            if drive_left <= 1e-6 or window_left <= 1e-6:
                self._take_reset()
                continue
            if self.drive_since_break >= cfg.drive_before_break - 1e-9:
                self._take_break()
                continue

            to_break = cfg.drive_before_break - self.drive_since_break
            miles_to_fuel = cfg.fuel_interval - self.miles_since_fuel
            max_h = min(drive_left, window_left, cycle_left, to_break)
            drive_h = min(max_h, remaining / cfg.avg_speed, miles_to_fuel / cfg.avg_speed)

            if drive_h <= 1e-6:
                self._take_reset()
                continue

            drive_miles = drive_h * cfg.avg_speed
            self._add(Duty.DRIVE, drive_h, label, miles=drive_miles)
            remaining -= drive_miles
            self.drive_since_reset += drive_h
            self.drive_since_break += drive_h
            self.cycle += drive_h
            self.miles_since_fuel += drive_miles
            self.total_miles += drive_miles

            if self.miles_since_fuel >= cfg.fuel_interval - 1e-6 and remaining > 1e-6:
                self._take_fuel()

    def plan(self, leg1_miles: float, leg2_miles: float, cycle_used: float) -> List[Segment]:
        self.cycle = max(0.0, cycle_used)
        self._drive_leg(leg1_miles, "Driving to pickup")
        self._on_duty_task(self.cfg.pickup_dropoff, "Pickup")
        self._drive_leg(leg2_miles, "Driving to dropoff")
        self._on_duty_task(self.cfg.pickup_dropoff, "Drop-off")
        return self.segs


@dataclass
class DaySheet:
    date: str
    rows: List[dict] = field(default_factory=list)
    totals: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "rows": self.rows,
            "totals": {k: round(v, 3) for k, v in self.totals.items()},
        }


def split_into_days(segs: List[Segment], start_dt: datetime) -> List[DaySheet]:
    """Slice the timeline into calendar-day grids in home-terminal time."""
    sheets: dict[str, DaySheet] = {}

    def sheet_for(d: datetime) -> DaySheet:
        key = d.strftime("%Y-%m-%d")
        if key not in sheets:
            sheets[key] = DaySheet(date=key, totals={s.value: 0.0 for s in Duty})
        return sheets[key]

    for seg in segs:
        seg_start = start_dt + timedelta(hours=seg.start_h)
        seg_end = start_dt + timedelta(hours=seg.end_h)
        cursor = seg_start
        first = True
        while cursor < seg_end:
            midnight = (cursor + timedelta(days=1)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            chunk_end = min(seg_end, midnight)
            day = sheet_for(cursor)
            start_min = cursor.hour * 60 + cursor.minute
            end_min = start_min + int(round((chunk_end - cursor).total_seconds() / 60))
            day.rows.append({
                "status": seg.status.value,
                "start_min": start_min,
                "end_min": min(end_min, 1440),
                # Only the first chunk of a segment carries the label/location,
                # so a status that crosses midnight isn't double-labelled.
                "label": seg.label if first else "",
                "location": seg.location if first else "",
            })
            day.totals[seg.status.value] += (chunk_end - cursor).total_seconds() / 3600
            cursor = chunk_end
            first = False

    return [sheets[k] for k in sorted(sheets)]


def summarize(segs: List[Segment], cfg: Config) -> dict:
    drive = sum(s.dur for s in segs if s.status == Duty.DRIVE)
    on = sum(s.dur for s in segs if s.status == Duty.ON)
    off = sum(s.dur for s in segs if s.status == Duty.OFF)
    sb = sum(s.dur for s in segs if s.status == Duty.SB)
    miles = sum(s.miles for s in segs)
    fuel_stops = sum(1 for s in segs if s.label == "Fuel stop")
    rests = sum(1 for s in segs if "10-hour rest" in s.label)
    restarts = sum(1 for s in segs if "34-hour restart" in s.label)
    breaks = sum(1 for s in segs if s.label == "30-minute break")
    return {
        "total_miles": round(miles),
        "total_drive_hours": round(drive, 2),
        "total_on_duty_hours": round(on, 2),
        "total_off_duty_hours": round(off + sb, 2),
        "total_elapsed_hours": round(segs[-1].end_h, 2) if segs else 0,
        "fuel_stops": fuel_stops,
        "ten_hour_rests": rests,
        "thirty_min_breaks": breaks,
        "thirty_four_hour_restarts": restarts,
        "avg_speed_mph": cfg.avg_speed,
    }