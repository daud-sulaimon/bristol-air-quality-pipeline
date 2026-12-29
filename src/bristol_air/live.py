"""Fetch the latest hourly readings from Bristol City Council's ArcGIS service.

The service only holds the most recent reading for each station, so an hour that is not collected
cannot be fetched later.
"""

from datetime import UTC, datetime

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SERVICE_URL = (
    "https://services2.arcgis.com/a4vR8lmmksFixzmB/ArcGIS/rest/services"
    "/AirQualityContinuousLatest/FeatureServer/0/query"
)
PAGE_SIZE = 1000

# Field names in the service -> names used in the database.
FIELDS = {
    "SiteID": "station_id",
    "Date_Time": "measured_at",
    "NOx": "nox",
    "NO2": "no2",
    "NO_": "no",
    "PM10": "pm10",
    "PM25": "pm2_5",
    "O3": "o3",
}


class ApiError(RuntimeError):
    """The service answered, but not with readings."""


def fetch_latest(url: str = SERVICE_URL) -> list[dict]:
    session = requests.Session()
    retry = Retry(total=4, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
    session.mount("https://", HTTPAdapter(max_retries=retry))

    records: list[dict] = []
    while True:
        response = session.get(
            url,
            params={
                "where": "1=1",
                "outFields": ",".join(FIELDS),
                "orderByFields": "OBJECTID",
                "returnGeometry": "false",
                "resultOffset": len(records),
                "resultRecordCount": PAGE_SIZE,
                "f": "json",
            },
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()

        # ArcGIS reports errors inside a normal HTTP 200 response.
        if "error" in payload or "features" not in payload:
            raise ApiError(f"unexpected response: {payload.get('error', payload)}")

        page = [_to_record(feature["attributes"]) for feature in payload["features"]]
        records.extend(page)
        if not page or not payload.get("exceededTransferLimit"):
            break

    if not records:
        raise ApiError("the service returned no stations")
    return records


def _to_record(attributes: dict) -> dict:
    missing = FIELDS.keys() - attributes.keys()
    if missing:
        raise ApiError(f"fields missing from the response: {sorted(missing)}")
    record = {name: attributes[field] for field, name in FIELDS.items()}
    if record["measured_at"] is not None:  # milliseconds since 1970
        record["measured_at"] = datetime.fromtimestamp(record["measured_at"] / 1000, tz=UTC)
    return record
