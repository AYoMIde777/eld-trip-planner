"""Thin wrapper around the OpenRouteService API (geocoding + HGV directions).

Uses the `driving-hgv` profile so the route reflects truck-legal roads rather
than a passenger-car route. Distances are converted to miles for the HOS engine.
"""

from __future__ import annotations

import math
from typing import List, Tuple

import json
import math
import urllib.error
import urllib.parse
import urllib.request

GEOCODE_URL = "https://api.openrouteservice.org/geocode/search"
REVERSE_URL = "https://api.openrouteservice.org/geocode/reverse"
DIRECTIONS_URL = "https://api.openrouteservice.org/v2/directions/driving-hgv/geojson"
METERS_PER_MILE = 1609.344
TIMEOUT = 25


class RoutingError(Exception):
    """Raised when geocoding or routing cannot be completed."""


def geocode(text: str, api_key: str) -> Tuple[float, float, str]:
    """Return (lng, lat, resolved_label) for a free-text place."""
    params = {"api_key": api_key, "text": text, "size": 1}
    url = f"{GEOCODE_URL}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise RoutingError(f"Geocoding failed for '{text}' (HTTP {exc.code}).") from exc
    except urllib.error.URLError as exc:
        raise RoutingError(f"Geocoding failed for '{text}': {exc}") from exc

    data = json.loads(body)
    features = data.get("features", [])
    if not features:
        raise RoutingError(f"Couldn't find a location matching '{text}'.")
    lng, lat = features[0]["geometry"]["coordinates"]
    label = features[0]["properties"].get("label", text)
    return lng, lat, label


def reverse_geocode(lng: float, lat: float, api_key: str) -> str:
    """Turn coordinates into a short 'City, ST' label. Returns '' on any failure
    so a missing label never breaks the whole trip response."""
    try:
        params = {"api_key": api_key, "point.lon": lng, "point.lat": lat, "size": 1}
        url = f"{REVERSE_URL}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            if resp.status != 200:
                return ""
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.HTTPError, urllib.error.URLError):
        return ""

    features = data.get("features", [])
    if not features:
        return ""
    p = features[0]["properties"]
    city = p.get("locality") or p.get("county") or p.get("region") or ""
    state = p.get("region_a") or ""
    if city and state:
        return f"{city}, {state}"
    return p.get("label", "")


def route(a: Tuple[float, float], b: Tuple[float, float], api_key: str) -> dict:
    """Route between two (lng, lat) points. Returns miles + geometry coords."""
    payload = json.dumps({"coordinates": [list(a), list(b)], "radiuses": [-1, -1]}).encode("utf-8")
    req = urllib.request.Request(
        DIRECTIONS_URL,
        data=payload,
        headers={"Authorization": api_key, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RoutingError(f"Routing failed (HTTP {exc.code}): {error_body[:200]}") from exc
    except urllib.error.URLError as exc:
        raise RoutingError(f"Routing failed: {exc}") from exc

    feature = json.loads(body)["features"][0]
    meters = feature["properties"]["summary"]["distance"]
    coords = feature["geometry"]["coordinates"]  # list of [lng, lat]
    return {"miles": meters / METERS_PER_MILE, "coords": coords}


def _haversine_miles(p1: List[float], p2: List[float]) -> float:
    lng1, lat1 = p1
    lng2, lat2 = p2
    r = 3958.7613  # earth radius, miles
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    h = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
         * math.sin(dlng / 2) ** 2)
    return 2 * r * math.asin(math.sqrt(h))


def point_at_mileage(coords: List[List[float]], target_miles: float) -> List[float]:
    """Interpolate the [lng, lat] point at a given distance along a polyline.

    `coords` is the concatenated route; `target_miles` is measured along that
    polyline's own geometry. Clamps to the endpoints.
    """
    if not coords:
        return [0.0, 0.0]
    if target_miles <= 0:
        return coords[0]
    travelled = 0.0
    for i in range(len(coords) - 1):
        seg = _haversine_miles(coords[i], coords[i + 1])
        if travelled + seg >= target_miles:
            frac = (target_miles - travelled) / seg if seg else 0.0
            lng = coords[i][0] + (coords[i + 1][0] - coords[i][0]) * frac
            lat = coords[i][1] + (coords[i + 1][1] - coords[i][1]) * frac
            return [lng, lat]
        travelled += seg
    return coords[-1]


def polyline_miles(coords: List[List[float]]) -> float:
    return sum(_haversine_miles(coords[i], coords[i + 1]) for i in range(len(coords) - 1))