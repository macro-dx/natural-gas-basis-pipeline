# Natural Gas Basis & Pipeline Capacity

Interactive US physical natural gas fundamentals workbench modeling 12-month regional basis forward curves, firm transportation (FT) pipeline spread-option valuation, Gulf Coast LNG feedgas differentials, and seasonal underground storage economics across six major hubs (`Waha`, `Houston Ship Channel`, `Katy`, `Eastern Gas South`, `SoCal Citygate`, and `Algonquin Citygate`).

## Methodology

- **Benchmark Anchor:** Live FRED Henry Hub spot (`DHHNGSP`) and 10Y Treasury (`DGS10`) combined with seasonal forward curve multipliers and regional physical basis profiles.
- **Firm Transportation (FT) Valuation:** Models physical pipeline capacity as a 12-month strip of monthly location-spread call options (Kirk 1995) net of compressor fuel retention and variable commodity charges, compared against FERC demand reservation tariffs.
- **Flow Regimes & Stress:** Supports *Baseline Flow*, *Pipe Outage Stress*, and *Winter Freeze* scenarios plus live interactive overrides for Henry Hub shock, FT demand tariff, basis volatility, and compressor fuel loss %.
- **Storage Economics:** Evaluates seasonal Jan-Apr withdrawal/injection spreads net of carry and variable cycling fees alongside regional working gas inventories vs. 5-year averages.

## Quick Start

```bash
uv venv .venv
source .venv/bin/activate
uv pip install -r requirements.txt
cp .env.example .env
python backend/scripts/generate_snapshots.py
pytest -q
uvicorn app.main:app --app-dir backend --reload --port 8000
```

## GitHub Actions Secret

Add `FRED_API_KEY` under **Settings -> Secrets and variables -> Actions** to refresh live Henry Hub spot prices automatically on weekdays.
