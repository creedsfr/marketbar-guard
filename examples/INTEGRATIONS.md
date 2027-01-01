# Connect MarketBar Guard to a research pipeline

These opt-in adapters are examples, not official integrations or endorsements. They
are tested with synthetic records and offline interface fixtures; the optional
provider packages are not required by the core distribution. Clone this repository
and run from its root after installing MarketBar Guard.

```bash
python -m pip install marketbar-guard
python -m examples.integrations
```

## 1. CCXT — fixed-duration candles

CCXT uses exchange candle arrays. Convert opening milliseconds to UTC close
timestamps **only** for known fixed-width intervals. CCXT may return an unfinished
latest candle or legitimate gaps when no trades occurred. Decide the finality
and completeness policy before validation. Do not manufacture availability evidence.

```python
from datetime import timedelta
from marketbar_guard import validate
from examples.integrations import ccxt_rows

# Offline stand-in for exchange.fetch_ohlcv("BTC/USDT", "1m")
candles = [[1767364200000, 10, 11, 9, 10.5, 120]]
report = validate(ccxt_rows("DEMO", candles, duration=timedelta(minutes=1)))
assert report.ok
```

[CCXT manual: OHLCV](https://github.com/ccxt/ccxt/wiki/manual#ohlcv-candlestick-charts)

## 2. pandas — validate before joining or resampling

```python
import pandas as pd
from marketbar_guard import validate
from examples.integrations import pandas_rows

frame = pd.DataFrame(
    {"open": [10], "high": [11], "low": [9], "close": [10.5], "volume": [120]},
    index=pd.DatetimeIndex(["2026-01-02T14:31:00Z"]),
)
report = validate(pandas_rows(frame, "DEMO", timestamp_kind="close"))
assert report.ok
```

Never localize an ambiguous or naive index without knowing its source timezone.

## 3. yfinance — intraday, one ticker at a time

```python
import yfinance as yf
from datetime import timedelta
from marketbar_guard import validate
from examples.integrations import yfinance_rows

# Optional network example; follow the provider's data-use terms.
df = yf.download("SPY", period="1d", interval="1m", ignore_tz=False,
                 auto_adjust=False, multi_level_index=False, keepna=True)
report = validate(yfinance_rows(df, "SPY", duration=timedelta(minutes=1)))
print(report.to_dict())
```

This example assumes verified full-width, open-labelled 1-minute candles, and
does not prove finality or point-in-time availability. Select one ticker and flat
columns first. Do not use this fixed-offset adapter for daily or irregular bars.
[yfinance download reference](https://ranaroussi.github.io/yfinance/reference/api/yfinance.download.html)

## 4. exchange_calendars — check expected one-minute coverage

```python
import exchange_calendars as xc
from marketbar_guard import validate
from examples.integrations import calendar_minute_grid, pandas_rows

cal = xc.get_calendar("XNYS", side="right")
expected = calendar_minute_grid(cal, "DEMO", "2026-01-02")
# Use a timezone-aware, close-labelled DataFrame from your trusted source.
report = validate(pandas_rows(frame, "DEMO", timestamp_kind="close"), expected=expected)
print(report.to_dict())
```

Use only if your vendor should emit a bar for every minute in this particular
session (a sparse trade-only dataset may legitimately omit bars). Validate that
the calendar matches the venue, dates, and feed convention.
[exchange_calendars](https://github.com/gerrymanoim/exchange_calendars)

## 5. Backtrader — refuse suspect input before simulation

```python
import backtrader as bt
from examples.integrations import backtrader_feed

feed = backtrader_feed(frame, "DEMO", timestamp_kind="close")
cerebro = bt.Cerebro()
cerebro.adddata(feed)
# Add and run your own strategy separately.
```

The adapter rejects all findings before constructing a feed, copies parsed values,
and uses UTC-naive close timestamps. It does not establish that a trading rule
or a backtest is valid. [Backtrader pandas data guide](https://www.backtrader.com/docu/pandas-datafeed/pandas-datafeed/)

## Feedback

If a source cannot fit this schema without changing its meaning, report a
minimal synthetic reproduction at the [issue tracker](https://github.com/creedsfr/marketbar-guard/issues).
Do not include account credentials, confidential market data, or API keys.
