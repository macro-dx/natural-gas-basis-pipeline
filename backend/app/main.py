from __future__ import annotations

from contextlib import asynccontextmanager
import json
from typing import Any, AsyncIterator, Dict

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import PROJECT_ROOT, settings
from app.models import BriefRequest, GasStressRequest
from app.quant.gas_engine import build_gas_universe_snapshot, evaluate_gas_hub
from app.quant.gas_hubs import GAS_HUB_MAP
from app.services.brief_service import generate_gas_brief, verify_access_code
from app.services.fred_client import get_market_anchors
from app.store import get_brief_quota, hash_client, init_db, record_brief_usage

SNAPSHOT_PATH = PROJECT_ROOT / "frontend" / "data" / "universe.json"
FRONTEND_DIR = PROJECT_ROOT / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(
    title="Natural Gas Basis & Pipeline Capacity",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def _load_universe() -> Dict[str, Any]:
    if SNAPSHOT_PATH.exists():
        return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    hh, hh_date, rf, source = get_market_anchors()
    return build_gas_universe_snapshot(hh, hh_date, rf_rate=rf, data_source=source)


@app.get("/api/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "natural-gas-basis-pipeline"}


@app.get("/api/universe")
def get_universe() -> Dict[str, Any]:
    return _load_universe()


@app.get("/api/hubs/{hub_id}")
def get_hub(hub_id: str) -> Dict[str, Any]:
    if hub_id not in GAS_HUB_MAP:
        raise HTTPException(status_code=404, detail=f"Hub '{hub_id}' not found.")
    universe = _load_universe()
    for h in universe.get("hubs", []):
        if h["id"] == hub_id:
            return {
                "henry_hub_usd": universe["henry_hub_usd"],
                "henry_hub_date": universe["henry_hub_date"],
                "hub": h,
            }
    raise HTTPException(status_code=404, detail=f"Hub '{hub_id}' not found.")


@app.post("/api/stress")
def run_stress(req: GasStressRequest) -> Dict[str, Any]:
    if req.hub_id not in GAS_HUB_MAP:
        raise HTTPException(status_code=404, detail=f"Hub '{req.hub_id}' not found.")
    evaluated = evaluate_gas_hub(
        req.hub_id,
        henry_hub_usd=req.henry_hub_usd,
        hh_shock_usd=req.hh_shock_usd,
        tariff_override=req.tariff_override,
        vol_mult=req.vol_mult,
        fuel_override_pct=req.fuel_override_pct,
    )
    return {
        "hub": evaluated,
        "active_regime": evaluated["regimes"][req.regime],
    }


@app.get("/api/brief/status")
def brief_status(request: Request) -> Dict[str, Any]:
    client_ip = request.client.host if request.client else "unknown"
    ua = request.headers.get("user-agent", "unknown")
    quota = get_brief_quota(hash_client(client_ip, ua))
    return {"code_required": bool(settings.brief_access_code.strip()), **quota}


@app.post("/api/brief")
def create_brief(req: BriefRequest, request: Request) -> Dict[str, Any]:
    if req.hub_id not in GAS_HUB_MAP:
        raise HTTPException(status_code=404, detail=f"Hub '{req.hub_id}' not found.")
    if not verify_access_code(req.access_code):
        raise HTTPException(status_code=403, detail="Invalid access code.")

    client_ip = request.client.host if request.client else "unknown"
    ua = request.headers.get("user-agent", "unknown")
    c_hash = hash_client(client_ip, ua)
    quota = get_brief_quota(c_hash)
    if quota["user_remaining"] <= 0:
        raise HTTPException(status_code=429, detail="Per-user brief limit reached (2 briefs max).")
    if quota["global_remaining"] <= 0:
        raise HTTPException(status_code=429, detail="Daily global brief cap reached (20/day).")

    universe = _load_universe()
    evaluated = evaluate_gas_hub(
        req.hub_id,
        henry_hub_usd=float(universe["henry_hub_usd"]),
        hh_shock_usd=req.hh_shock_usd,
    )
    regime_data = evaluated["regimes"][req.regime]
    result = generate_gas_brief(evaluated, regime_data)
    record_brief_usage(c_hash, req.hub_id, req.regime)
    updated_quota = get_brief_quota(c_hash)
    return {
        "hub_id": req.hub_id,
        "regime": req.regime,
        "source": result["source"],
        "brief": result["brief"],
        "quota": updated_quota,
    }


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
