"""POST /api/plan/ — turns trip inputs into a route, stops, and ELD log sheets."""

from __future__ import annotations

from datetime import datetime, timezone

from django.conf import settings  # type: ignore[import]
from rest_framework import status  # type: ignore[import]
from rest_framework.decorators import api_view  # type: ignore[import]
from rest_framework.response import Response  # type: ignore[import]

from .hos_engine import Config, TripPlanner, split_into_days, summarize
from .routing import (
    RoutingError, geocode, point_at_mileage, polyline_miles, reverse_geocode, route,
)
from .serializers import TripRequestSerializer

# Which engine events become map markers, and how the frontend styles them.
STOP_LABELS = {
    "Fuel stop": "fuel",
    "10-hour rest (resets 11 & 14 hr clocks)": "rest",
    "34-hour restart (resets 70-hr cycle)": "restart",
    "30-minute break": "break",
    "Pickup": "pickup",
    "Drop-off": "dropoff",
}
# Labels that should get a "bracket" + city under the grid on the log sheet.
LOCATED_EVENTS = set(STOP_LABELS)


@api_view(["POST"])
def plan_trip(request):
    serializer = TripRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data

    api_key = settings.ORS_API_KEY
    if not api_key:
        return Response(
            {"detail": "Server is missing ORS_API_KEY. Set it in the backend .env."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    try:
        cur_lng, cur_lat, cur_label = geocode(data["current_location"], api_key)
        pu_lng, pu_lat, pu_label = geocode(data["pickup_location"], api_key)
        do_lng, do_lat, do_label = geocode(data["dropoff_location"], api_key)

        leg1 = route((cur_lng, cur_lat), (pu_lng, pu_lat), api_key)
        leg2 = route((pu_lng, pu_lat), (do_lng, do_lat), api_key)
    except RoutingError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    # Run the HOS engine on the real leg distances.
    cfg = Config()
    planner = TripPlanner(cfg)
    segs = planner.plan(leg1["miles"], leg2["miles"], data["current_cycle_used"])

    start_dt = data.get("start_datetime") or datetime.now(timezone.utc)
    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=timezone.utc)

    # Concatenated geometry for placing stops by mileage.
    full_coords = leg1["coords"] + leg2["coords"]
    geo_total = polyline_miles(full_coords)
    engine_total = leg1["miles"] + leg2["miles"]
    scale = (geo_total / engine_total) if engine_total else 1.0

    # Reverse-geocode with a small cache so we never look up the same point twice.
    geo_cache: dict[tuple[float, float], str] = {}

    def city_of(lng: float, lat: float) -> str:
        key = (round(lng, 3), round(lat, 3))
        if key not in geo_cache:
            geo_cache[key] = reverse_geocode(lng, lat, api_key)
        return geo_cache[key]

    cur_city = city_of(cur_lng, cur_lat) or cur_label
    pu_city = city_of(pu_lng, pu_lat) or pu_label
    do_city = city_of(do_lng, do_lat) or do_label

    # Attach a "City, ST" to the start and to each located event, so the log
    # sheet can draw a bracket + location under every duty-status change.
    for i, seg in enumerate(segs):
        if i == 0:
            seg.location = cur_city
        elif seg.label == "Pickup":
            seg.location = pu_city
        elif seg.label == "Drop-off":
            seg.location = do_city
        elif seg.label in LOCATED_EVENTS:
            lng, lat = point_at_mileage(full_coords, seg.cum_miles * scale)
            seg.location = city_of(lng, lat)

    days = [d.to_dict() for d in split_into_days(segs, start_dt)]

    stops = []
    for seg in segs:
        marker_type = STOP_LABELS.get(seg.label)
        if not marker_type:
            continue
        lng, lat = point_at_mileage(full_coords, seg.cum_miles * scale)
        stops.append({
            "type": marker_type,
            "label": seg.label,
            "city": seg.location,
            "lat": lat,
            "lng": lng,
            "at_hour": round(seg.start_h, 2),
            "duration_hours": round(seg.dur, 2),
            "cum_miles": round(seg.cum_miles),
        })

    response = {
        "inputs": {
            "current": {"query": data["current_location"], "label": cur_label,
                        "city": cur_city, "lat": cur_lat, "lng": cur_lng},
            "pickup": {"query": data["pickup_location"], "label": pu_label,
                       "city": pu_city, "lat": pu_lat, "lng": pu_lng},
            "dropoff": {"query": data["dropoff_location"], "label": do_label,
                        "city": do_city, "lat": do_lat, "lng": do_lng},
            "current_cycle_used": data["current_cycle_used"],
            "start_datetime": start_dt.isoformat(),
        },
        "route": {
            "coordinates": full_coords,
            "leg1_miles": round(leg1["miles"], 1),
            "leg2_miles": round(leg2["miles"], 1),
        },
        "stops": stops,
        "segments": [s.to_dict() for s in segs],
        "days": days,
        "summary": summarize(segs, cfg),
        "assumptions": {
            "cycle_rule": "70 hours / 8 days",
            "avg_speed_mph": cfg.avg_speed,
            "fuel_every_miles": cfg.fuel_interval,
            "pickup_dropoff_hours": cfg.pickup_dropoff,
            "adverse_conditions": False,
        },
    }
    return Response(response, status=status.HTTP_200_OK)