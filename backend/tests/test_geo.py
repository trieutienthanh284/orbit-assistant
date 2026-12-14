"""Công thức di chuyển mục 8 + geocode/route qua gateway với server giả (nghiệm thu 0.2 #6)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import httpx
import pytest

from orbit.core.geo import LOCAL_TZ, haversine_km, is_peak, nominatim_precision, rough_minutes, travel_minutes
from tests.conftest import make_client, orbit_of, run

NOON = datetime(2026, 12, 15, 12, 0, tzinfo=LOCAL_TZ)
PEAK_AM = datetime(2026, 12, 15, 7, 30, tzinfo=LOCAL_TZ)
PEAK_PM = datetime(2026, 12, 15, 17, 0, tzinfo=LOCAL_TZ)


@pytest.mark.parametrize(
    ("base", "depart", "expected"),
    [
        (10, NOON, 15),
        (12, NOON, 20),
        (25, NOON, 35),  # ví dụ spec mục 8
        (10, PEAK_AM, 30),
        (25, PEAK_PM, 45),  # giờ cao điểm
        (15, NOON, 20),
        (15.5, NOON, 30),
        (0, NOON, 5),
        (10, None, 15),
    ],
)
def test_travel_formula(base: float, depart: datetime | None, expected: int) -> None:
    assert travel_minutes(base, depart) == expected


def test_peak_boundaries_and_city_factor() -> None:
    assert is_peak(datetime(2026, 1, 1, 7, 0), ["07:00-09:00"]) and not is_peak(
        datetime(2026, 1, 1, 9, 0), ["07:00-09:00"]
    )
    assert is_peak(datetime(2026, 1, 1, 19, 29), ["16:30-19:30"]) and not is_peak(
        datetime(2026, 1, 1, 16, 29), ["16:30-19:30"]
    )
    assert travel_minutes(10, NOON, {"city_factor": 1.5}) == 20  # 15 + 5


def test_rough_estimate() -> None:
    assert rough_minutes(10) == pytest.approx(10 * 1.4 / 25 * 60)
    assert haversine_km(21.0, 105.8, 21.0, 105.8) == 0
    assert 1.0 < haversine_km(21.0285, 105.8542, 21.0378, 105.8342) < 3.0


def test_nominatim_precision() -> None:
    assert nominatim_precision({"address": {"house_number": "12", "road": "Phố Giả"}}) == "house"
    assert (
        nominatim_precision({"class": "highway", "addresstype": "road", "address": {"road": "Phố Giả"}})
        == "street"
    )
    assert nominatim_precision({"addresstype": "suburb", "address": {}}) == "area"


def fake_geo(ors_ok: bool):
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if req.url.host == "nominatim.openstreetmap.org":
            return httpx.Response(
                200,
                json=[
                    {
                        "display_name": "Phố Giả, Phường Giả, Hà Nội",
                        "lat": "21.03",
                        "lon": "105.85",
                        "class": "highway",
                        "addresstype": "road",
                        "address": {"road": "Phố Giả"},
                    }
                ],
            )
        if req.url.host == "api.openrouteservice.org":
            if not ors_ok:
                return httpx.Response(500, text="quota")
            return httpx.Response(200, json={"routes": [{"summary": {"duration": 600, "distance": 4200}}]})
        return httpx.Response(404)

    return seen, httpx.MockTransport(handler)


def test_geocode_and_route_via_gateway(
    home: Path, modules_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ORS_API_KEY", "fake-ors")
    monkeypatch.setenv("NOMINATIM_EMAIL", "user@example.com")
    seen, transport = fake_geo(ors_ok=True)
    with make_client(home, http_transport=transport) as c:
        geo = orbit_of(c).geo
        orbit_of(c).gateway.rate_limit = 0
        places = run(c, geo.geocode, "Phố Giả, Hà Nội")
        assert places[0].lat == 21.03 and places[0].precision == "street"
        run(c, geo.geocode, "phố giả, hà nội")  # cache theo chuỗi đã fold → không gọi lại
        nomi = [r for r in seen if r.url.host == "nominatim.openstreetmap.org"]
        assert len(nomi) == 1
        assert (
            "user@example.com" not in str(nomi[0].url) and "user@example.com" in nomi[0].headers["user-agent"]
        )

        r = run(c, lambda: geo.route((21.03, 105.85), (21.05, 105.80), NOON))
        assert (r.provider, r.base_minutes, r.minutes, r.km, r.rough) == ("ors", 10.0, 15, 4.2, False)
        assert seen[-1].headers["authorization"] == "fake-ors"
        r2 = run(c, lambda: geo.route((21.0301, 105.8501), (21.0501, 105.8001), PEAK_AM))  # cache ~100 m
        assert (r2.provider, r2.minutes, r2.peak) == ("ors", 30, True)
        assert len([x for x in seen if x.url.host == "api.openrouteservice.org"]) == 1
        cap = c.get("/api/capabilities").json()
        assert any(x["name"] == "geo.route" for x in cap)


def test_route_falls_back_to_rough_estimate(
    home: Path, modules_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ORS_API_KEY", "fake-ors")
    _, transport = fake_geo(ors_ok=False)
    with make_client(home, http_transport=transport) as c:
        orbit_of(c).gateway.rate_limit = 0
        r = run(c, lambda: orbit_of(c).geo.route((21.0285, 105.8542), (21.0378, 105.8342), NOON))
        assert r.provider == "rough" and r.rough
        expected = travel_minutes(rough_minutes(haversine_km(21.0285, 105.8542, 21.0378, 105.8342)), NOON)
        assert r.minutes == expected
    # không có key ORS → ước tính thô luôn, không gọi mạng
    monkeypatch.delenv("ORS_API_KEY")
    seen, transport = fake_geo(ors_ok=True)
    with make_client(home, http_transport=transport) as c:
        r = run(c, lambda: orbit_of(c).geo.route((21.0, 105.8), (21.01, 105.81), None))
        assert r.rough and not [x for x in seen if x.url.host == "api.openrouteservice.org"]
