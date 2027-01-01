"""Provider-neutral adapters. Optional libraries are not runtime dependencies.

All adapters preserve input order and require explicit bar time semantics.
No adapter fabricates availability evidence or a stable instrument ID.
"""
from datetime import datetime, timedelta, timezone
from marketbar_guard import validate

FIELDS = ("open", "high", "low", "close", "volume")


def _close(stamp, *, timestamp_kind, duration):
    if not isinstance(stamp, datetime) or stamp.utcoffset() is None:
        raise ValueError("timezone-aware datetime required")
    if timestamp_kind == "close":
        if duration is not None:
            raise ValueError("duration is only used for open-labelled bars")
        return stamp.astimezone(timezone.utc)
    if timestamp_kind != "open" or not isinstance(duration, timedelta) or duration <= timedelta(0):
        raise ValueError("open-labelled bars require a positive fixed duration")
    return stamp.astimezone(timezone.utc) + duration


def ccxt_rows(symbol, candles, *, duration):
    """Adapt CCXT-style [open_ms, O, H, L, C, V] records.

    Only fixed-duration candles. No automatic gap filling or dropping.
    The last candle may still be incomplete: independently check finality.
    """
    for item in candles:
        if len(item) != 6 or type(item[0]) is not int:
            raise ValueError("expected six fields and integer opening milliseconds")
        stamp = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=item[0])
        yield dict(symbol=symbol, timestamp=_close(stamp, timestamp_kind="open", duration=duration),
                   **dict(zip(FIELDS, item[1:])))


def pandas_rows(frame, symbol, *, timestamp_kind, duration=None):
    """Adapt a single-symbol pandas DataFrame with a timezone-aware DatetimeIndex.

    Optional available_at and instrument_id columns are passed through unchanged.
    Column names are case-insensitive; duplicate names and MultiIndex are rejected.
    """
    cols = {}
    for c in frame.columns:
        if not isinstance(c, str) or c.lower() in cols:
            raise ValueError("select a single ticker and unique flat columns first")
        cols[c.lower()] = c
    missing = set(FIELDS) - cols.keys()
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    for stamp, values in zip(frame.index, frame.itertuples(index=False, name=None)):
        record = dict(zip(frame.columns, values))
        row = dict(symbol=symbol, timestamp=_close(stamp, timestamp_kind=timestamp_kind,
                                                   duration=duration))
        row.update({f: record[cols[f]] for f in FIELDS})
        for f in ("available_at", "instrument_id"):
            if f in cols:
                row[f] = record[cols[f]]
        yield row


def yfinance_rows(frame, symbol, *, duration):
    """Adapt a single-ticker intraday yfinance frame, with open-labelled times.

    Use only verified full-width, fixed-duration bars. Daily/weekly bars and
    session-shortened bars require distinct close times, not this convenience.
    """
    return pandas_rows(frame, symbol, timestamp_kind="open", duration=duration)


def calendar_minute_grid(calendar, symbol, session):
    """Expected 1-minute close timestamps from an exchange_calendars right-sided calendar.

    Right side includes the session close, excludes the open, and accounts
    for scheduled breaks. Does not invent missing observations.
    """
    if calendar.side != "right":
        raise ValueError("construct the exchange calendar with side='right'")
    return [(symbol, _close(t, timestamp_kind="close", duration=None))
            for t in calendar.session_minutes(session)]


def backtrader_feed(frame, symbol, *, timestamp_kind, duration=None, **checks):
    """Create a Backtrader PandasData feed only after validation passes.

    The converted feed uses UTC-naive close labels as explicitly required by
    the example's downstream convention. Price/volume conversion to float is
    explicit; the authoritative report retains exact decimal values.
    """
    report = validate(pandas_rows(frame, symbol, timestamp_kind=timestamp_kind,
                                  duration=duration), **checks)
    if not report.ok:
        raise ValueError(f"data rejected: {report.to_dict()}")
    import pandas as pd
    import backtrader as bt
    # Do not feed a modified original or mutate it in place.
    clean = pd.DataFrame([{f: float(getattr(bar, f)) for f in FIELDS}
                          for bar in report.bars],
                         index=pd.DatetimeIndex([bar.timestamp for bar in report.bars])
                         .tz_convert("UTC").tz_localize(None))
    return bt.feeds.PandasData(dataname=clean, openinterest=None)


if __name__ == "__main__":
    sample = [[1767364200000, "10", "11", "9", "10.5", "120"],
              [1767364260000, "10.5", "12", "10", "11", "150"]]
    report = validate(ccxt_rows("DEMO", sample, duration=timedelta(minutes=1)),
                      interval=timedelta(minutes=1))
    print(report.to_dict())
