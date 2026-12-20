from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class GasStressRequest(BaseModel):
    hub_id: str
    regime: Literal["baseline", "constrained", "cold"] = "baseline"
    henry_hub_usd: float = Field(default=3.29, ge=1.0, le=20.0)
    hh_shock_usd: float = Field(default=0.0, ge=-2.0, le=8.0)
    tariff_override: Optional[float] = Field(default=None, ge=0.05, le=3.0)
    vol_mult: float = Field(default=1.0, ge=0.5, le=2.5)
    fuel_override_pct: Optional[float] = Field(default=None, ge=0.2, le=6.0)


class BriefRequest(BaseModel):
    hub_id: str
    regime: Literal["baseline", "constrained", "cold"] = "baseline"
    access_code: str = Field(..., min_length=1, max_length=64)
    hh_shock_usd: float = Field(default=0.0, ge=-2.0, le=8.0)
