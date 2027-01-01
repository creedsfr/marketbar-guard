# MarketBar Guard

**Trust the bars before trusting the backtest.**

[![CI](https://github.com/creedsfr/marketbar-guard/actions/workflows/ci.yml/badge.svg)](https://github.com/creedsfr/marketbar-guard/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/marketbar-guard)](https://pypi.org/project/marketbar-guard/)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![License MIT](https://img.shields.io/badge/License-MIT-169873)
![Dependencies zero](https://img.shields.io/badge/runtime_dependencies-0-1F2937)

[Live playground](https://marketbar-guard-playground.youngpanel.chatgpt.site) · [Quick start](#quick-start) · [Integration examples](examples/INTEGRATIONS.md) · [Real-data audit](examples/BTCUSD_Data_Quality_Audit.ipynb) · [GitHub Action](https://github.com/creedsfr/marketbar-guard-action) · [Checks](#checks-and-options) · [Python API](#python-api) · [Contribute](CONTRIBUTING.md)

Catch malformed market bars, duplicate observations and obvious point-in-time mistakes **before** they enter a research dataset.

MarketBar Guard is a small, dependency-free Python validator for OHLCV CSV files. It emits actionable, machine-readable findings without silently changing, dropping or filling the source data. It is a data-quality tool, not a trading signal, price feed, or backtesting engine.

## Data-quality gate

```mermaid
flowchart LR
    A["CSV / Python rows"] --> B["Schema + decimal parsing"]
    B --> C["OHLC + timestamp checks"]
    C --> D["Availability + identity"]
    D --> E["Expected-grid coverage"]
    E --> F{"Clean report?"}
    F -->|"Yes"| G["Eligible for downstream review"]
    F -->|"No"| H["Investigate JSON findings"]
```

This gate is deliberately provider-neutral. It does not require a subscription, trading data vendor, or API key.

## Quick start

**[Try the interactive playground](https://marketbar-guard-playground.youngpanel.chatgpt.site)** — no installation or account required. It demonstrates a browser-local subset of the checks; use the Python validator for authoritative exact-decimal and coverage checks.

**[Five integration examples](examples/INTEGRATIONS.md):** CCXT, pandas, yfinance, exchange_calendars and Backtrader. These are optional, community-oriented examples tested with synthetic inputs, not official provider integrations.

**[Reproducible BTC/USD audit](examples/BTCUSD_Data_Quality_Audit.ipynb):** 1,440 real one-minute observations (CC BY 4.0, source credited in the notebook) passed structural checks; 108 flat zero-volume rows still require provider provenance. A controlled corruption of the same sample produced four findings. [Measured results](examples/audit_results.json).

**[GitHub Action](https://github.com/creedsfr/marketbar-guard-action):** run the validator automatically in CI and retain JSON diagnostics.

Requires Python 3.10+. Install the published package from [PyPI](https://pypi.org/project/marketbar-guard/):

```sh
python -m pip install marketbar-guard
marketbar-guard --help
```

### Try the synthetic demo

Clone the repository for the example CSV files. Use the exact published release tag for a reproducible demonstration.

```sh
git clone --branch v0.1.1 https://github.com/creedsfr/marketbar-guard.git
cd marketbar-guard
python -m pip install marketbar-guard==0.1.1
marketbar-guard examples/bars.csv --require-availability --expected-grid examples/expected.csv
```

The synthetic example produces this clean JSON report:

```json
{
  "ok": true,
  "rows": 2,
  "valid_rows": 2,
  "issue_count": 0,
  "issues": []
}
```

Run the intentionally broken example to see diagnostics:

```sh
marketbar-guard examples/bad_bars.csv --require-instrument-id
```

The broken fixture fails with four findings: inconsistent OHLC values, negative volume, a timezone-equivalent duplicate, and conflicting instrument identity. This makes it easy to reproduce the validation without external data.

### Use it in an ingestion pipeline

```sh
marketbar-guard input.csv --require-availability --expected-grid expected.csv > report.json
```

Stop ingestion on a nonzero exit code. The report identifies which observations failed and why. Use your own trusted expected grid; malformed CSV, blank grid symbols, and duplicate grid observations are rejected rather than silently repaired.

Exit codes: **0** = clean, **1** = findings, **2** = invalid input/configuration. This makes it usable as a build or data-ingestion gate.

## CSV schema

| Column | Meaning |
|---|---|
| symbol | Case-sensitive source symbol |
| timestamp | ISO 8601 bar **close** timestamp, explicit timezone required |
| open, high, low, close | Finite decimal prices |
| volume | Nonnegative finite decimal |
| available_at (optional) | When the observation was actually available, ISO 8601 with timezone |
| instrument_id (optional) | Stable instrument identity, supplied by your data source |

MarketBar Guard normalizes timestamps to UTC for comparisons. A bar is unique per symbol and UTC timestamp; prices and volume retain decimal precision.

## Checks and options

- OHLC consistency, finite values, nonnegative volume
- Duplicate bars (including equivalent timestamps in different time zones)
- Out-of-order timestamps within a symbol
- Optional positive-price policy (off by default; some futures have traded below zero)
- Optional UTC-epoch interval alignment, distinct from missing-bar detection
- Availability evidence and future-data checks
- Stable instrument-ID conflicts within a symbol
- Explicit expected-bar-grid comparison (missing and unexpected valid bars)

```sh
marketbar-guard bars.csv --as-of 2026-01-02T15:00:00Z --interval-seconds 60
marketbar-guard bars.csv --expected-grid expected.csv --require-instrument-id
```

For expected coverage, supply your own calendar-derived CSV containing `symbol,timestamp`. The validator does **not** guess holidays, market hours, half days, interruptions or daylight-saving sessions. It also does not establish whether timestamps or supplied availability evidence are truthful.

## Python API

```python
from marketbar_guard import validate_csv

report = validate_csv("examples/bars.csv",
    as_of="2026-01-02T14:33:00Z",
    require_instrument_id=True)
print(report.to_dict())
assert report.ok
```

A report includes row-level findings and parsed bars; only consume `report.bars` when your data-quality gate allows it. `valid_rows` means no row-level findings, not that the entire dataset is safe (coverage errors and identity conflicts can still invalidate the full dataset).

## What this version does not do

- No exchange calendar generation, adjustments, splits/dividends, point-in-time symbol database or provider reconciliation.
- Stable IDs and availability times must come from trusted sources; no look-ahead guarantee without verifying those inputs.
- One in-memory report; not a streaming or large-scale warehouse validator.
- No live market data, financial recommendations, or claimed performance. The optional notebook includes a fixed, attributed real-data excerpt.

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for proposed improvements. The CSV demo fixtures are synthetic. The real-data audit notebook contains a separately licensed CC BY 4.0 excerpt; see its attribution.

## License

Code: MIT. Embedded data in the audit notebook: CC BY 4.0. Not affiliated with any exchange, broker or data provider.
