"""Tests that assert the engine never produces an HOS-illegal schedule.

Run from the backend/ directory:  python manage.py test trips
or standalone:                    python -m pytest trips/tests.py
"""

from datetime import datetime

from django.test import SimpleTestCase

from .hos_engine import Config, Duty, TripPlanner, split_into_days


def _max_continuous_drive_between_resets(segs, cfg):
    """Largest run of driving hours uninterrupted by a 10h+ rest."""
    worst = 0.0
    run = 0.0
    for s in segs:
        if s.status == Duty.DRIVE:
            run += s.dur
        elif s.dur >= cfg.reset_off - 1e-6 and s.status in (Duty.OFF, Duty.SB):
            worst = max(worst, run)
            run = 0.0
    return max(worst, run)


class EngineComplianceTests(SimpleTestCase):
    def setUp(self):
        self.cfg = Config()

    def _check_invariants(self, leg1, leg2, cycle_used):
        planner = TripPlanner(self.cfg)
        segs = planner.plan(leg1, leg2, cycle_used)

        # 1) Driving between two 10h resets never exceeds 11 hours.
        self.assertLessEqual(
            _max_continuous_drive_between_resets(segs, self.cfg),
            self.cfg.max_drive + 1e-6,
        )

        # 2) Never more than 8 cumulative driving hours without a >=30 min break.
        drive_since_break = 0.0
        for s in segs:
            if s.status == Duty.DRIVE:
                drive_since_break += s.dur
                self.assertLessEqual(drive_since_break, self.cfg.drive_before_break + 1e-6)
            elif s.dur >= self.cfg.break_duration - 1e-6:
                drive_since_break = 0.0

        # 3) No driving past the 14-hour window since the last 10h reset.
        window_start = 0.0
        for s in segs:
            if s.status == Duty.DRIVE:
                self.assertLessEqual(
                    s.end_h - window_start, self.cfg.max_window + 1e-6
                )
            if s.dur >= self.cfg.reset_off - 1e-6 and s.status in (Duty.OFF, Duty.SB):
                window_start = s.end_h

        # 4) Total miles driven matches the requested trip distance.
        driven = sum(s.miles for s in segs)
        self.assertAlmostEqual(driven, leg1 + leg2, places=1)

        return segs

    def test_short_trip_single_day(self):
        segs = self._check_invariants(50, 150, 10)
        # 200 mi at 55 mph ~= 3.6 h driving, plus 2 h pickup/dropoff -> one day.
        days = split_into_days(segs, datetime(2026, 6, 9, 8, 0))
        self.assertEqual(len(days), 1)

    def test_long_trip_multiple_resets(self):
        segs = self._check_invariants(200, 1800, 20)
        rests = [s for s in segs if "10-hour rest" in s.label]
        self.assertGreaterEqual(len(rests), 2)

    def test_fuel_stop_appears_within_first_1000_miles(self):
        segs = self._check_invariants(0, 1500, 0)
        fuels = [s for s in segs if s.label == "Fuel stop"]
        self.assertGreaterEqual(len(fuels), 1)
        self.assertLessEqual(fuels[0].cum_miles, self.cfg.fuel_interval + 1e-6)

    def test_restart_triggered_when_cycle_nearly_full(self):
        # Start with 68 of 70 cycle hours used and a long trip -> must restart.
        segs = self._check_invariants(100, 1600, 68)
        restarts = [s for s in segs if "34-hour restart" in s.label]
        self.assertGreaterEqual(len(restarts), 1)

    def test_daily_totals_never_exceed_24h(self):
        segs = self._check_invariants(300, 1700, 15)
        for day in split_into_days(segs, datetime(2026, 6, 9, 6, 0)):
            self.assertLessEqual(sum(day.totals.values()), 24 + 1e-6)
