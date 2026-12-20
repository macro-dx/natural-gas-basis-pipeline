from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.quant.gas_engine import (
    build_gas_universe_snapshot,
    compute_hub_regime,
    kirk_location_spread_option,
)
from app.quant.gas_hubs import GAS_HUB_IDS, GAS_HUB_MAP


def test_six_gas_hubs_complete():
    snap = build_gas_universe_snapshot(3.29, "2026-12-15", rf_rate=0.0499)
    assert snap["hub_count"] == 6
    assert [h["id"] for h in snap["hubs"]] == GAS_HUB_IDS
    for h in snap["hubs"]:
        assert set(h["regimes"].keys()) == {"baseline", "constrained", "cold"}
        for r in h["regimes"].values():
            assert len(r["monthly"]) == 12


def test_kirk_location_spread_option_positive_extrinsic():
    intrinsic = max(0.0, 3.60 - (1.02 * 3.40 + 0.03))
    opt = kirk_location_spread_option(
        f_sink=3.60,
        f_src=3.40,
        fuel_mult=1.02,
        variable_cost=0.03,
        vol_sink=0.55,
        vol_src=0.50,
        corr=0.65,
        tenor_years=0.5,
    )
    assert opt > intrinsic + 0.15


def test_waha_outage_widens_discount_and_ft_value():
    base = compute_hub_regime(GAS_HUB_MAP["WAHA"], "baseline", 3.29)
    outage = compute_hub_regime(GAS_HUB_MAP["WAHA"], "constrained", 3.29)
    assert outage["avg_basis"] < base["avg_basis"]
    assert outage["ft_fair_value"] > base["ft_fair_value"]


def test_algonquin_cold_snap_spikes_jan_feb_basis():
    base = compute_hub_regime(GAS_HUB_MAP["AGT_CG"], "baseline", 3.29)
    cold = compute_hub_regime(GAS_HUB_MAP["AGT_CG"], "cold", 3.29)
    assert cold["monthly"][0]["hub_price"] > base["monthly"][0]["hub_price"] + 2.0
    assert cold["storage_spread_jan_apr"] > base["storage_spread_jan_apr"]


def test_api_health_universe_and_stress():
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    r_uni = client.get("/api/universe")
    assert r_uni.status_code == 200
    assert r_uni.json()["hub_count"] == 6

    r_stress = client.post(
        "/api/stress",
        json={
            "hub_id": "DOM_SOUTH",
            "regime": "cold",
            "henry_hub_usd": 3.50,
            "hh_shock_usd": 0.75,
            "tariff_override": 0.90,
            "vol_mult": 1.25,
        },
    )
    assert r_stress.status_code == 200
    assert r_stress.json()["hub"]["id"] == "DOM_SOUTH"


def test_brief_requires_valid_code():
    client = TestClient(app)
    r = client.post("/api/brief", json={"hub_id": "WAHA", "regime": "baseline", "access_code": "INVALID"})
    assert r.status_code == 403
