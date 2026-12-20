from __future__ import annotations

import hmac
from typing import Any, Dict

from openai import OpenAI

from app.config import settings


def verify_access_code(submitted: str) -> bool:
    expected = settings.brief_access_code.strip()
    if not expected:
        return True
    return hmac.compare_digest(submitted.strip(), expected)


def _deterministic_brief(hub_data: Dict[str, Any], regime_data: Dict[str, Any]) -> str:
    return (
        f"Basis & Forward Posture ({hub_data['name']}, {regime_data['regime'].title()} Regime): "
        f"The 12-month strip averages ${regime_data['avg_hub_price']:.2f}/MMBtu, trading at a "
        f"${regime_data['avg_basis']:+.2f}/MMBtu basis differential to Henry Hub. "
        f"Regional storage sits at {hub_data['storage_fill_pct']}% fill ({hub_data['storage_diff_bcf']:+d} Bcf vs. 5-year norm).\n\n"
        f"Firm Transportation Economics ({hub_data['corridor']}): Average corridor spread is "
        f"${regime_data['avg_corridor_spread']:+.2f}/MMBtu across {regime_data['itm_months']}/12 in-the-money months. "
        f"Valued as a strip of monthly location-spread options, FT capacity clears at ${regime_data['ft_fair_value']:.2f}/MMBtu-day "
        f"(${regime_data['avg_intrinsic']:.2f} intrinsic + ${regime_data['avg_extrinsic']:.2f} extrinsic), yielding "
        f"${regime_data['net_ft_margin']:+.2f}/MMBtu net of the ${regime_data['ft_demand_tariff']:.2f} demand tariff "
        f"({regime_data['annual_pnl_10k_m']:+.2f}M/yr per 10,000 MMBtu/day).\n\n"
        f"Storage & Commercial Risk: The Jan-Apr seasonal spread stands at ${regime_data['storage_spread_jan_apr']:+.2f}/MMBtu "
        f"(${regime_data['storage_net_margin']:+.2f} net of carry). Desks should monitor maintenance utilization "
        f"({hub_data['pipe_util_pct']}%) and lock basis hedges ahead of shoulder turnaround windows."
    )


def generate_gas_brief(hub_data: Dict[str, Any], regime_data: Dict[str, Any]) -> Dict[str, Any]:
    if not settings.openai_api_key:
        return {"source": "deterministic", "brief": _deterministic_brief(hub_data, regime_data)}

    prompt = (
        "You are a senior physical natural gas fundamentals and midstream structuring analyst. "
        "Write a crisp 3-paragraph institutional desk brief (no markdown headings, no em-dashes, "
        "under 170 words) covering: (1) 12-month basis posture and storage balance, (2) firm transportation "
        "option value vs. FERC demand tariff and fuel loss, and (3) seasonal storage arbitrage and hedging implications.\n\n"
        f"Hub: {hub_data['name']} ({hub_data['code']}, {hub_data['region']})\n"
        f"Corridor: {hub_data['corridor']} ({hub_data['pipeline_name']})\n"
        f"Regime: {regime_data['regime']}\n"
        f"12M Avg Hub Price: ${regime_data['avg_hub_price']:.2f}/MMBtu | Avg Basis: ${regime_data['avg_basis']:+.2f}/MMBtu\n"
        f"Avg Corridor Spread: ${regime_data['avg_corridor_spread']:+.2f}/MMBtu | ITM Months: {regime_data['itm_months']}/12\n"
        f"FT Demand Tariff: ${regime_data['ft_demand_tariff']:.2f} | Fuel Loss: {regime_data['fuel_loss_pct']}%\n"
        f"FT Fair Value: ${regime_data['ft_fair_value']:.2f} (Intrinsic ${regime_data['avg_intrinsic']:.2f} + Extrinsic ${regime_data['avg_extrinsic']:.2f})\n"
        f"Net FT Margin: ${regime_data['net_ft_margin']:+.2f}/MMBtu ({regime_data['annual_pnl_10k_m']:+.2f}M/yr per 10k/d)\n"
        f"Jan-Apr Storage Spread: ${regime_data['storage_spread_jan_apr']:+.2f} (Net ${regime_data['storage_net_margin']:+.2f})\n"
        f"Storage Fill: {hub_data['storage_fill_pct']}% ({hub_data['storage_diff_bcf']:+d} Bcf vs 5Y avg) | Pipe Util: {hub_data['pipe_util_pct']}%"
    )

    try:
        client = OpenAI(api_key=settings.openai_api_key)
        resp = client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": "Concise institutional gas desk analyst. Avoid long dashes."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.25,
            max_tokens=320,
        )
        text = (resp.choices[0].message.content or "").strip()
        if text:
            return {"source": "live", "brief": text}
    except Exception:
        pass

    return {"source": "deterministic", "brief": _deterministic_brief(hub_data, regime_data)}
