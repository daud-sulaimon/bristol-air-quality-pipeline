from datetime import UTC, datetime

import pytest
import responses

from bristol_air import live


def feature(site_id, time=1798552800000, **values):
    attributes = dict.fromkeys(live.FIELDS) | {"SiteID": site_id, "Date_Time": time} | values
    return {"attributes": attributes}


@responses.activate
def test_fields_are_renamed_and_times_converted():
    responses.get(live.SERVICE_URL, json={"features": [feature(501, NO_=22.3, PM25=4)]})

    [record] = live.fetch_latest()

    assert record["station_id"] == 501
    assert record["measured_at"] == datetime(2026, 12, 29, 14, tzinfo=UTC)
    assert record["no"] == 22.3
    assert record["pm2_5"] == 4


@responses.activate
def test_stations_without_a_reading_are_kept():
    responses.get(live.SERVICE_URL, json={"features": [feature(463, time=None)]})
    assert live.fetch_latest()[0]["measured_at"] is None


@responses.activate
def test_all_pages_are_fetched():
    first = {"features": [feature(501), feature(270)], "exceededTransferLimit": True}
    responses.get(live.SERVICE_URL, json=first)
    responses.get(live.SERVICE_URL, json={"features": [feature(203)]})

    assert [record["station_id"] for record in live.fetch_latest()] == [501, 270, 203]
    assert responses.calls[1].request.params["resultOffset"] == "2"


@responses.activate
@pytest.mark.parametrize(
    "payload",
    [
        {"error": {"code": 400, "message": "Invalid query"}},
        {"features": []},
        {"features": [{"attributes": {"SiteID": 501}}]},
    ],
    ids=["error inside a 200", "no stations", "missing fields"],
)
def test_unusable_responses_raise(payload):
    responses.get(live.SERVICE_URL, json=payload)
    with pytest.raises(live.ApiError):
        live.fetch_latest()
