# ELD Trip Planner

A full-stack app for property-carrying truck drivers. Enter a current
location, pickup, dropoff, and how many cycle hours you've already used, and
it maps the route, places every required stop (fuel, breaks, 10-hour rests,
34-hour restarts), and **draws filled-out FMCSA daily log sheets** for the
whole trip.

- **Backend:** Django + Django REST Framework
- **Frontend:** React (Vite) + Leaflet
- **Routing / geocoding:** OpenRouteService (free tier, truck `driving-hgv` profile)
- **Map tiles:** OpenStreetMap

## Hours-of-Service rules implemented

Property-carrying driver on the **70 hr / 8 day** cycle, no adverse driving
conditions (per the brief). All limits come from 49 CFR Part 395:

| Rule | What the engine does |
|------|----------------------|
| 11-hour driving limit | Caps driving at 11 h per duty period |
| 14-hour window | No driving past the 14th on-duty hour |
| 30-minute break | Inserted after 8 cumulative driving hours |
| 70 hr / 8 day cycle | Seeded by the "current cycle used" input |
| 34-hour restart | Auto-inserted when the cycle would block driving |
| 10-hour reset | Restores the 11- and 14-hour clocks |

**Assumptions** (configurable in `backend/trips/hos_engine.py`): 55 mph average
speed, fuel stop every 1,000 miles (0.5 h on-duty each), 1 hour on-duty at
pickup and at dropoff.

The engine is plain Python with no Django imports, and ships with a test suite
that asserts no schedule it produces can ever violate these limits:

```bash
cd backend
python manage.py test trips      # 5 compliance tests
```

## Run locally

### 1. Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # then add your ORS_API_KEY
python manage.py runserver        # http://localhost:8000
```

Get a free OpenRouteService key at <https://openrouteservice.org/dev/#/signup>.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173
```

In dev, Vite proxies `/api` to `localhost:8000`, so no CORS setup is needed.

## API

`POST /api/plan/`

```json
{
  "current_location": "Dallas, TX",
  "pickup_location": "Oklahoma City, OK",
  "dropoff_location": "Denver, CO",
  "current_cycle_used": 14
}
```

Returns route geometry, geolocated `stops`, a `segments` timeline, per-day
`days` (each with minute-level `rows` the frontend draws onto the log grid),
and a `summary`.

## Deploy

Two pieces, both on free tiers:

**Backend → Render** (a `render.yaml` blueprint is included)
1. Push this repo to GitHub.
2. Render → New → Blueprint → select the repo.
3. Set `ORS_API_KEY` and `CORS_ALLOWED_ORIGINS` (your Vercel URL) in the dashboard.

**Frontend → Vercel**
1. Vercel → New Project → import the repo, set **Root Directory** to `frontend`.
2. Add env var `VITE_API_BASE` = your Render backend URL.
3. Deploy. (`vercel.json` handles SPA routing.)

> Django doesn't run well as a pure Vercel deployment (serverless), so the
> backend goes on Render/Railway and the frontend on Vercel — a common split.

## Project layout

```
backend/
  eld_backend/        Django project (settings, urls, wsgi)
  trips/
    hos_engine.py     HOS scheduling engine (framework-agnostic)
    routing.py        OpenRouteService geocode + HGV routing + interpolation
    views.py          /api/plan/ endpoint
    tests.py          HOS compliance tests
frontend/
  src/
    components/
      TripForm.jsx    Inputs
      RouteMap.jsx    Leaflet map + stop markers
      LogSheet.jsx    SVG daily log sheet (the duty-status grid)
      TripSummary.jsx Stat strip + compliance chips
    App.jsx
```

## Loom walkthrough — suggested beats (3–5 min)

1. Demo the hosted app: load the example trip, show the map with fuel/rest pins.
2. Scroll the log sheets — point out the duty-status line, per-row totals, and
   how a long trip produces multiple sheets.
3. Open `hos_engine.py`: walk the `_drive_leg` loop and the four limits.
4. Run `python manage.py test trips` to show the compliance tests pass.
5. Show `views.py` tying geocoding + routing + the engine together.
