import pytest
import requests

from frontend import api_client, charts, data, vehicle_map


def vehicle(**overrides):
    base = {"bike_id": "b1", "vehicle_type_id": "dott_bicycle", "lat": 48.85, "lon": 2.35,
            "battery_percent": 50.0, "battery_level": "ok", "range_km": 20.0,
            "is_disabled": False, "is_reserved": False, "is_available": True,
            "last_reported": "2026-12-04T10:00:00+00:00"}
    return {**base, **overrides}


FLEET = data.to_frame([
    vehicle(battery_percent=10.0, battery_level="critical", range_km=4.0,
            is_disabled=True, is_available=False),
    vehicle(bike_id="b2", battery_percent=30.0, battery_level="low", range_km=12.0,
            is_reserved=True, is_available=False),
    vehicle(bike_id="b3", battery_percent=None, battery_level="unknown", range_km=None,
            is_disabled=None, is_available=False),
    vehicle(bike_id="b4"),
])


def test_kpis_follow_the_selection():
    assert data.kpis(FLEET) == {
        "total": 4, "available": 1, "avg_battery": 30.0, "critical": 1,
        "disabled": 1, "reserved": 1, "avg_range": 12.0,
    }


def test_empty_selection():
    empty = data.to_frame([])
    assert data.kpis(empty)["total"] == 0
    assert data.kpis(empty)["avg_battery"] is None
    assert vehicle_map.rows(empty) == []


def test_distributions():
    assert data.level_counts(FLEET)["count"].tolist() == [1, 1, 1, 1]
    statuses = dict(data.status_counts(FLEET).values.tolist())
    assert statuses == {"Disponible": 1, "Réservé": 1, "Désactivé": 1, "Inconnu": 1}
    assert data.type_counts(FLEET).values.tolist() == [["dott_bicycle", 4]]


def test_filter_params_only_send_active_filters():
    assert data.filter_params(100, (0, data.MAX_RANGE_KM), "Tous", "Tous") == {}
    assert data.filter_params(20, (5, 50), "Disponibles", "dott_bicycle") == {
        "battery_below": 20, "min_range_km": 5, "max_range_km": 50,
        "available": "true", "vehicle_type": "dott_bicycle",
    }
    assert data.filter_params(100, (0, data.MAX_RANGE_KM), "Indisponibles", "Tous") == {
        "available": "false"}


def test_map_colours_and_escapes_popup():
    rows = vehicle_map.rows(data.to_frame([
        vehicle(bike_id="<script>x</script>", battery_percent=10.0, battery_level="critical"),
    ]))
    lat, lon, colour, popup = rows[0]
    assert (lat, lon, colour) == (48.85, 2.35, charts.LEVEL_COLOURS["critical"])
    assert "<script>" not in popup and "10 %" in popup
    assert "n/d" in vehicle_map.rows(FLEET)[2][3]
    page = vehicle_map.build(FLEET).get_root().render()
    assert "circleMarker" in page
    # Les groupes sont neutres : rouge, orange et vert restent réservés à la batterie.
    assert vehicle_map.CLUSTER_COLOUR in page


def test_figures_have_data():
    history = data.history_frame([{"snapshot_ts": "2026-12-04T10:00:00+00:00",
                                   "avg_battery_percent": 53.0, "critical": 5,
                                   "total": 10, "avg_range_km": 39.0}])
    for figure in charts.current(FLEET) + charts.evolution(history):
        assert figure.data
    assert len(charts.current(FLEET)) + len(charts.evolution(history)) == 7


class Response:
    def __init__(self, status, body):
        self.status_code, self.body = status, body

    def json(self):
        if self.body is None:
            raise ValueError("not json")
        return self.body


def client_returning(*responses):
    calls, queue = [], list(responses)

    def get(url, params=None, timeout=None):
        calls.append((url, params))
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    return api_client.ApiClient("http://api/", get=get), calls


def envelope(value, total=None):
    return Response(200, {"success": True, "data": value, "meta": {"total": total}})


def test_client_reads_every_page():
    client, calls = client_returning(envelope([1, 2], 3), envelope([3], 3))
    assert client.vehicles({"battery_below": 20}) == [1, 2, 3]
    assert calls[1][1] == {"battery_below": 20, "limit": api_client.PAGE_SIZE, "offset": 2}
    assert calls[0][0] == "http://api/api/vehicles"


def test_client_missing_data_is_none_and_history_uses_period():
    client, calls = client_returning(Response(404, {}), envelope([]))
    assert client.latest_run() is None
    assert client.history(6) == []
    assert "from" in calls[1][1]


@pytest.mark.parametrize("response", [
    requests.ConnectionError(), Response(503, {"error": "Base de données indisponible."}),
    Response(200, None), Response(429, None),
])
def test_client_failures_raise_api_error(response):
    client, _ = client_returning(response)
    with pytest.raises(api_client.ApiError):
        client.vehicle_types()
