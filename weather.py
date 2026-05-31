from datetime import datetime

import requests

NASA_URL        = "https://power.larc.nasa.gov/api/temporal/hourly/point"
OPEN_METEO_URL  = "https://archive-api.open-meteo.com/v1/archive"


def _fetch_nasa(lat: float, lon: float, start: str, end: str) -> dict[str, float]:
    try:
        resp = requests.get(
            NASA_URL,
            params={
                "parameters": "ALLSKY_SFC_SW_DWN",
                "community":  "RE",
                "longitude":  lon,
                "latitude":   lat,
                "start":      start.replace("-", ""),
                "end":        end.replace("-", ""),
                "format":     "JSON",
            },
            timeout=60,
        )
        resp.raise_for_status()
        raw = resp.json()["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]
    except Exception:
        return {}

    result: dict[str, float] = {}
    for key, value in raw.items():
        # key format: YYYYMMDDHH (10 chars); -999 is NASA's fill value for missing data
        if len(key) != 10 or value == -999:
            continue
        ts = datetime.strptime(key, "%Y%m%d%H").strftime("%Y-%m-%dT%H:%M")
        result[ts] = float(value)
    return result


def _fetch_openmeteo(lat: float, lon: float, start: str, end: str) -> dict[str, float]:
    try:
        resp = requests.get(
            OPEN_METEO_URL,
            params={
                "latitude":   lat,
                "longitude":  lon,
                "start_date": start,
                "end_date":   end,
                "hourly":     "shortwave_radiation",
                "timezone":   "UTC",
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        return {}

    times     = data["hourly"]["time"]
    radiation = data["hourly"]["shortwave_radiation"]
    return {ts: float(val) for ts, val in zip(times, radiation) if val is not None}


def fetch_radiation(lat: float, lon: float, start: str, end: str) -> dict[str, float]:
    """NASA POWER first; Open-Meteo /v1/archive as fallback."""
    data = _fetch_nasa(lat, lon, start, end)
    return data if data else _fetch_openmeteo(lat, lon, start, end)
