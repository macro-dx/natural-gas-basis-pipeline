from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class GasHubSpec:
    id: str
    code: str
    short: str
    name: str
    region: str
    corridor: str
    source_hub: str
    sink_hub: str
    pipeline_name: str
    ft_demand_tariff: float  # $/MMBtu-day FERC recourse reservation charge
    variable_commodity: float  # $/MMBtu variable transport charge
    fuel_loss_pct: float  # % compressor fuel retention
    basis_vol: float  # annualized spread volatility for Kirk location-spread option
    src_vol: float
    sink_vol: float
    corr: float
    storage_fill_pct: int
    storage_diff_bcf: int  # vs 5-yr average
    pipe_util_pct: int
    # 12-month seasonal basis vs Henry Hub ($/MMBtu, Jan..Dec)
    basis_curve: List[float]
    # 12-month sink basis vs Henry Hub ($/MMBtu, Jan..Dec)
    sink_basis_curve: List[float]
    desk_thesis: str


MONTHS: List[str] = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# Seasonal Henry Hub curve multipliers relative to spot/annual anchor
HH_SEASONAL_MULT: List[float] = [1.20, 1.13, 0.96, 0.91, 0.93, 0.98, 1.03, 1.05, 0.99, 0.97, 1.04, 1.16]
BASE_HENRY_HUB: float = 3.29

GAS_HUB_SPECS: List[GasHubSpec] = [
    GasHubSpec(
        id="WAHA",
        code="WAHA",
        short="Waha",
        name="Waha Hub (Permian)",
        region="Permian Basin",
        corridor="Waha -> Houston Ship Channel",
        source_hub="Waha Hub",
        sink_hub="Houston Ship Channel",
        pipeline_name="Permian Highway / Matterhorn",
        ft_demand_tariff=0.68,
        variable_commodity=0.03,
        fuel_loss_pct=1.8,
        basis_vol=0.72,
        src_vol=0.62,
        sink_vol=0.44,
        corr=0.64,
        storage_fill_pct=88,
        storage_diff_bcf=48,
        pipe_util_pct=97,
        basis_curve=[-0.95, -1.05, -1.35, -1.55, -1.40, -1.15, -0.98, -0.92, -1.18, -1.45, -1.22, -0.98],
        sink_basis_curve=[0.12, 0.08, 0.02, -0.02, 0.00, 0.04, 0.06, 0.08, 0.04, 0.00, 0.05, 0.10],
        desk_thesis=(
            "Associated gas growth in the Permian keeps Waha takeaway pipes near full utilization; "
            "spring and fall maintenance outages frequently push spot basis below -$2.00/MMBtu, "
            "making firm transport to Gulf Coast LNG hubs highly valuable."
        ),
    ),
    GasHubSpec(
        id="HSC",
        code="HSC",
        short="Houston SC",
        name="Houston Ship Channel",
        region="Texas Gulf Coast",
        corridor="HSC -> Henry Hub",
        source_hub="Houston Ship Channel",
        sink_hub="Henry Hub",
        pipeline_name="Kinder Morgan Texas / NGPL",
        ft_demand_tariff=0.24,
        variable_commodity=0.02,
        fuel_loss_pct=1.1,
        basis_vol=0.34,
        src_vol=0.44,
        sink_vol=0.42,
        corr=0.88,
        storage_fill_pct=84,
        storage_diff_bcf=31,
        pipe_util_pct=89,
        basis_curve=[0.12, 0.08, 0.02, -0.02, 0.00, 0.04, 0.06, 0.08, 0.04, 0.00, 0.05, 0.10],
        sink_basis_curve=[0.22, 0.18, 0.12, 0.08, 0.10, 0.14, 0.18, 0.20, 0.14, 0.10, 0.15, 0.22],
        desk_thesis=(
            "Gulf Coast industrial and LNG feedgas benchmark trading tight to Henry Hub; "
            "basis widens moderately during peak summer ERCOT power burn and coastal LNG terminal expansions."
        ),
    ),
    GasHubSpec(
        id="KATY",
        code="KATY",
        short="Katy",
        name="Katy Hub",
        region="East Texas",
        corridor="Waha -> Katy Hub",
        source_hub="Katy Hub",
        sink_hub="Houston Ship Channel",
        pipeline_name="Energy Transfer / Oasis",
        ft_demand_tariff=0.58,
        variable_commodity=0.02,
        fuel_loss_pct=1.5,
        basis_vol=0.46,
        src_vol=0.48,
        sink_vol=0.44,
        corr=0.80,
        storage_fill_pct=86,
        storage_diff_bcf=36,
        pipe_util_pct=91,
        basis_curve=[-0.04, -0.06, -0.12, -0.15, -0.12, -0.08, -0.05, -0.04, -0.08, -0.14, -0.09, -0.05],
        sink_basis_curve=[0.12, 0.08, 0.02, -0.02, 0.00, 0.04, 0.06, 0.08, 0.04, 0.00, 0.05, 0.10],
        desk_thesis=(
            "Major Texas intrastate balancing and storage hub connecting Permian supply "
            "with Houston power generators and coastal LNG exporters."
        ),
    ),
    GasHubSpec(
        id="DOM_SOUTH",
        code="EGS",
        short="Eastern Gas S",
        name="Eastern Gas South",
        region="Appalachia / Marcellus",
        corridor="Eastern Gas S -> Transco Z6 NY",
        source_hub="Eastern Gas South",
        sink_hub="Transco Zone 6 NY",
        pipeline_name="Transco / Texas Eastern",
        ft_demand_tariff=0.85,
        variable_commodity=0.04,
        fuel_loss_pct=2.1,
        basis_vol=0.84,
        src_vol=0.52,
        sink_vol=0.74,
        corr=0.58,
        storage_fill_pct=90,
        storage_diff_bcf=64,
        pipe_util_pct=95,
        basis_curve=[-0.62, -0.68, -0.88, -1.05, -1.08, -0.98, -0.86, -0.84, -0.96, -1.12, -0.88, -0.68],
        sink_basis_curve=[2.15, 1.85, 0.35, -0.15, -0.20, -0.05, 0.12, 0.15, -0.10, -0.25, 0.28, 1.55],
        desk_thesis=(
            "Structurally discounted Marcellus/Utica supply basin; firm transport into Transco Zone 6 NY "
            "carries large winter option value when Northeast heating demand spikes."
        ),
    ),
    GasHubSpec(
        id="SOCAL_CG",
        code="SOCAL",
        short="SoCal CG",
        name="SoCal Citygate",
        region="Southern California",
        corridor="Permian / San Juan -> SoCal CG",
        source_hub="San Juan / Waha",
        sink_hub="SoCal Citygate",
        pipeline_name="El Paso Natural Gas / Transwestern",
        ft_demand_tariff=0.78,
        variable_commodity=0.04,
        fuel_loss_pct=2.4,
        basis_vol=0.76,
        src_vol=0.54,
        sink_vol=0.68,
        corr=0.62,
        storage_fill_pct=76,
        storage_diff_bcf=-18,
        pipe_util_pct=88,
        basis_curve=[1.85, 1.50, 0.75, 0.48, 0.45, 0.72, 1.15, 1.32, 0.98, 0.65, 1.12, 1.95],
        sink_basis_curve=[2.45, 2.05, 1.15, 0.82, 0.78, 1.10, 1.58, 1.78, 1.38, 0.98, 1.55, 2.55],
        desk_thesis=(
            "Import-dependent western citygate sensitive to Aliso Canyon storage caps, El Paso pipeline "
            "maintenance, and summer CAISO evening gas-fired power ramps."
        ),
    ),
    GasHubSpec(
        id="AGT_CG",
        code="AGT",
        short="Algonquin",
        name="Algonquin Citygate",
        region="New England",
        corridor="TETCO M3 -> Algonquin CG",
        source_hub="TETCO M3",
        sink_hub="Algonquin Citygate",
        pipeline_name="Algonquin Gas Transmission",
        ft_demand_tariff=0.92,
        variable_commodity=0.05,
        fuel_loss_pct=2.2,
        basis_vol=0.95,
        src_vol=0.58,
        sink_vol=0.88,
        corr=0.60,
        storage_fill_pct=79,
        storage_diff_bcf=-9,
        pipe_util_pct=94,
        basis_curve=[5.40, 4.65, 1.45, 0.45, 0.35, 0.52, 0.78, 0.85, 0.55, 0.48, 1.40, 3.85],
        sink_basis_curve=[6.20, 5.35, 1.80, 0.65, 0.52, 0.72, 1.02, 1.12, 0.78, 0.68, 1.75, 4.50],
        desk_thesis=(
            "Most severely winter-constrained US gas citygate; limited interstate pipeline takeaway forces "
            "LNG-parity pricing during Jan-Feb cold snaps, creating extreme option value for firm winter transport."
        ),
    ),
]

GAS_HUB_MAP: Dict[str, GasHubSpec] = {h.id: h for h in GAS_HUB_SPECS}
GAS_HUB_IDS: List[str] = [h.id for h in GAS_HUB_SPECS]
