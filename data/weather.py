import json
import math
import os
import time
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime, timedelta, timezone

URL = "https://api.open-meteo.com/v1/forecast"
CACHE_DIR = Path(__file__).parent / "cache"
WEATHER_FRESH_S = 30 * 60   # weather saved less than 30 minutes ago is reused, so we ask Open-Meteo less often

# Backup source when Open-Meteo refuses (HTTP 429 on shared servers): MET Norway, free, no key.
# Its terms ask every app to name itself in the User-Agent with a contact (email or website),
# and the data is CC BY 4.0. The contact is kept out of the code: set MET_CONTACT in .env / Streamlit secrets.
MET_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"


def met_headers():
    contact = os.getenv("MET_CONTACT", "").strip()
    return {"User-Agent": f"flood-risk-agent/1.0 {contact}".strip()}


MET_HEADERS = met_headers()  # older name, kept so other files keep working


def valid_coords(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return False
    return math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180

def in_jordan(lat, lon):
    return 29.18 <= float(lat) <= 33.38 and 34.88 <= float(lon) <= 39.30

def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0

def get_json(url, params, headers=None):
    full = url + "?" + urllib.parse.urlencode(params, safe=",")
    request = urllib.request.Request(full, headers=headers or {})
    for attempt in range(2):
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            # 429 = Too Many Requests: Open-Meteo is busy, wait 2 seconds and try once more
            if error.code != 429 or attempt == 1:
                raise
            time.sleep(2)


def fetch_with_cache(name, lat, lon, fetch, fresh_for=0):
    """fresh_for = seconds a saved result is reused without asking the internet again."""
    if not valid_coords(lat, lon):
        return {"ok": False, "data_quality": "unavailable", "error": "invalid_coordinates"}
    if not in_jordan(lat, lon):
        return {"ok": False, "data_quality": "unavailable", "error": "outside_coverage_area"}
    lat, lon = float(lat), float(lon)
    path = CACHE_DIR / f"{name}_{lat:.4f}_{lon:.4f}.json"
    if fresh_for:
        try:
