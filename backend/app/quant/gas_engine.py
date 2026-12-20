from __future__ import annotations

import math
from typing import Any, Dict, List

import numpy as np
from scipy.stats import norm

from app.quant.gas_hubs import (
    GAS_HUB_MAP,
    GAS_HUB_SPECS,
    HH_SEASONAL_MULT,
    MONTHS,
    GasHubSpec,
)


def kirk_location_spread_option(
    f_sink: float,
    f_src: float,
    fuel_mult: float,
    variable_cost: float,
    vol_sink: float,
    vol_src: float,
    corr: float,
    tenor_years: float,
    rf_rate: float = 0.043,
) -> float:
    """
    Kirk (1995) analytical approximation for a monthly physical pipeline capacity call option:
        Payoff = max(F_sink - (1 + fuel_pct) * F_src - variable_cost, 0)
    Returns discounted option value in $/MMBtu.
    """
    strike_src = max(0.05, fuel_mult * max(f_src, 0.05))
    k_total = strike_src + max(0.0, variable_cost)
    df = math.exp(-rf_rate * max(tenor_years, 0.0))
    intrinsic = df * max(0.0, f_sink - k_total)

    if f_sink <= 0.05 or tenor_years <= 1e-6:
        return round(intrinsic, 4)

    f_eff = f_sink / k_total
    weight = strike_src / k_total
    var_eff = (
        vol_sink**2
        + (weight * vol_src) ** 2
        - 2.0 * corr * vol_sink * (weight * vol_src)
    )
    sigma_eff = math.sqrt(max(var_eff, 1e-6))
    sqrt_t = math.sqrt(tenor_years)

    d1 = (math.log(max(f_eff, 1e-6)) + 0.5 * (sigma_eff**2) * tenor_years) / (sigma_eff * sqrt_t)
    d2 = d1 - sigma_eff * sqrt_t
    val = df * (f_sink * float(norm.cdf(d1)) - k_total * float(norm.cdf(d2)))
    return round(max(intrinsic, val), 4)


def compute_hub_regime(
    hub: GasHubSpec,
    regime: str,
    henry_hub_usd: float,
    *,
    hh_shock_usd: float = 0.0,
    tariff_override: float | None = None,
    vol_mult: float = 1.0,
    fuel_override_pct: float | None = None,
    rf_rate: float = 0.043,
) -> Dict[str, Any]:
    if regime not in ("baseline", "constrained", "cold"):
        raise ValueError(f"Unsupported regime '{regime}'.")

    tariff = hub.ft_demand_tariff if tariff_override is None else tariff_override
    fuel_pct = hub.fuel_loss_pct if fuel_override_pct is None else fuel_override_pct
    fuel_mult = 1.0 + (fuel_pct / 100.0)

    hh_anchor = max(1.0, henry_hub_usd + hh_shock_usd)
    monthly: List[Dict[str, Any]] = []

    for idx, month in enumerate(MONTHS):
        hh_m = hh_anchor * HH_SEASONAL_MULT[idx]
        if regime == "cold" and idx in (0, 1, 11):
            hh_m += 1.15

        b = hub.basis_curve[idx]
        sb = hub.sink_basis_curve[idx]
        if regime == "constrained":
            b = b * 1.45 if b < 0 else b + 0.55
            sb = sb + 0.20
        elif regime == "cold" and idx in (0, 1, 11):
            b = b * 1.55 if b > 0 else b - 0.35
            sb = sb * 1.45

        hub_px = max(0.15, hh_m + b)
        sink_px = max(0.25, hh_m + sb)
        corridor_spread = sink_px - hub_px
        fuel_cost = hub_px * (fuel_pct / 100.0)
        all_in_hurdle = tariff + fuel_cost + hub.variable_commodity
        intrinsic_m = max(0.0, corridor_spread - fuel_cost - hub.variable_commodity)

        regime_vol_mult = 1.0 if regime == "baseline" else (1.30 if regime == "constrained" else 1.45)
        eff_vol_mult = vol_mult * regime_vol_mult
        tenor = (idx + 0.5) / 12.0

        opt_val = kirk_location_spread_option(
            f_sink=sink_px,
            f_src=hub_px,
            fuel_mult=fuel_mult,
            variable_cost=hub.variable_commodity,
            vol_sink=hub.sink_vol * eff_vol_mult,
            vol_src=hub.src_vol * eff_vol_mult,
            corr=hub.corr,
            tenor_years=tenor,
            rf_rate=rf_rate,
        )
        extrinsic_m = max(0.0, opt_val - intrinsic_m)
        net_ft_m = opt_val - tariff

        monthly.append(
            {
                "month": month,
                "henry_hub": round(hh_m, 2),
                "basis": round(b, 2),
                "hub_price": round(hub_px, 2),
                "sink_price": round(sink_px, 2),
                "corridor_spread": round(corridor_spread, 2),
                "fuel_cost": round(fuel_cost, 3),
                "all_in_hurdle": round(all_in_hurdle, 2),
                "intrinsic": round(intrinsic_m, 2),
                "extrinsic": round(extrinsic_m, 2),
                "ft_option_value": round(opt_val, 2),
                "net_ft_margin": round(net_ft_m, 2),
                "is_itm": corridor_spread > all_in_hurdle,
            }
        )

    avg_hub_px = float(np.mean([m["hub_price"] for m in monthly]))
    avg_basis = float(np.mean([m["basis"] for m in monthly]))
    avg_spread = float(np.mean([m["corridor_spread"] for m in monthly]))
    avg_fuel = float(np.mean([m["fuel_cost"] for m in monthly]))
    avg_hurdle = float(np.mean([m["all_in_hurdle"] for m in monthly]))
    avg_intrinsic = float(np.mean([m["intrinsic"] for m in monthly]))
    avg_extrinsic = float(np.mean([m["extrinsic"] for m in monthly]))
    ft_fair_value = float(np.mean([m["ft_option_value"] for m in monthly]))
    net_ft_margin = ft_fair_value - tariff
    itm_months = sum(1 for m in monthly if m["is_itm"])
    # Annual P&L ($M) on a standard 10,000 MMBtu/day firm transport contract
    annual_pnl_10k_m = (net_ft_margin * 10000.0 * 365.0) / 1e6

    # Seasonal storage economics (Jan withdrawal vs Apr injection, $0.35/MMBtu carry + inj/wdw fee)
    storage_spread = monthly[0]["hub_price"] - monthly[3]["hub_price"]
    storage_carry = 0.35
    storage_net = storage_spread - storage_carry

    return {
        "regime": regime,
        "ft_demand_tariff": round(tariff, 2),
        "fuel_loss_pct": round(fuel_pct, 2),
        "avg_hub_price": round(avg_hub_px, 2),
        "avg_basis": round(avg_basis, 2),
        "avg_corridor_spread": round(avg_spread, 2),
        "avg_fuel_cost": round(avg_fuel, 2),
        "avg_all_in_hurdle": round(avg_hurdle, 2),
        "avg_intrinsic": round(avg_intrinsic, 2),
        "avg_extrinsic": round(avg_extrinsic, 2),
        "ft_fair_value": round(ft_fair_value, 2),
        "net_ft_margin": round(net_ft_margin, 2),
        "annual_pnl_10k_m": round(annual_pnl_10k_m, 2),
        "itm_months": itm_months,
        "storage_spread_jan_apr": round(storage_spread, 2),
        "storage_net_margin": round(storage_net, 2),
        "monthly": monthly,
    }


def evaluate_gas_hub(
    hub_id: str,
    henry_hub_usd: float,
    *,
    hh_shock_usd: float = 0.0,
    tariff_override: float | None = None,
    vol_mult: float = 1.0,
    fuel_override_pct: float | None = None,
    rf_rate: float = 0.043,
) -> Dict[str, Any]:
    if hub_id not in GAS_HUB_MAP:
        raise ValueError(f"Unknown hub_id '{hub_id}'.")
    hub = GAS_HUB_MAP[hub_id]
    regimes = {
        r: compute_hub_regime(
            hub,
            r,
            henry_hub_usd,
            hh_shock_usd=hh_shock_usd,
            tariff_override=tariff_override,
            vol_mult=vol_mult,
            fuel_override_pct=fuel_override_pct,
            rf_rate=rf_rate,
        )
        for r in ("baseline", "constrained", "cold")
    }
    return {
        "id": hub.id,
        "code": hub.code,
        "short": hub.short,
        "name": hub.name,
        "region": hub.region,
        "corridor": hub.corridor,
        "source_hub": hub.source_hub,
        "sink_hub": hub.sink_hub,
        "pipeline_name": hub.pipeline_name,
        "ft_demand_tariff": hub.ft_demand_tariff,
        "variable_commodity": hub.variable_commodity,
        "fuel_loss_pct": hub.fuel_loss_pct,
        "storage_fill_pct": hub.storage_fill_pct,
        "storage_diff_bcf": hub.storage_diff_bcf,
        "pipe_util_pct": hub.pipe_util_pct,
        "desk_thesis": hub.desk_thesis,
        "regimes": regimes,
    }


def build_gas_universe_snapshot(
    henry_hub_usd: float,
    henry_hub_date: str,
    rf_rate: float = 0.043,
    data_source: str = "FRED Henry Hub Spot (DHHNGSP) & Public Pipeline/Storage Benchmarks",
) -> Dict[str, Any]:
    hubs = [evaluate_gas_hub(h.id, henry_hub_usd, rf_rate=rf_rate) for h in GAS_HUB_SPECS]
    return {
        "henry_hub_usd": round(henry_hub_usd, 2),
        "henry_hub_date": henry_hub_date,
        "rf_rate": round(rf_rate, 4),
        "data_source": data_source,
        "hub_count": len(hubs),
        "hubs": hubs,
    }
