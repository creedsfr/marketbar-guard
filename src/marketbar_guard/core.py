"""Deterministic, non-mutating validation of explicit OHLCV observations."""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable, Mapping, TextIO


REQUIRED = ("symbol", "timestamp", "open", "high", "low", "close", "volume")


@dataclass(frozen=True)
class Issue:
    code: str
    message: str
    row: int | None = None
    symbol: str | None = None
    timestamp: str | None = None


@dataclass(frozen=True)
class Bar:
    symbol: str
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    available_at: datetime | None = None
    instrument_id: str | None = None


@dataclass
class Report:
    rows: int
    valid_rows: int
    issues: list[Issue]
    bars: list[Bar]

    @property
    def ok(self) -> bool:
        return not self.issues

    def to_dict(self) -> dict:
        return {"ok": self.ok, "rows": self.rows, "valid_rows": self.valid_rows,
                "issue_count": len(self.issues),
                "issues": [asdict(issue) for issue in self.issues]}


def utc(value: object) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    if dt.utcoffset() is None:
        raise ValueError("timezone offset required")
    return dt.astimezone(timezone.utc)


def number(value: object) -> Decimal:
    if value is None or isinstance(value, bool):
        raise ValueError("number required")
    try:
        n = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError("invalid decimal") from None
    if not n.is_finite():
        raise ValueError("finite number required")
    return n


def validate(rows: Iterable[Mapping[str, object]], *,
             as_of: datetime | str | None = None,
             require_availability: bool = False,
             require_positive_prices: bool = False,
             interval: timedelta | None = None,
             expected: Iterable[tuple[str, datetime | str]] | None = None,
             require_instrument_id: bool = False) -> Report:
    """Validate rows in input order. Timestamps represent bar close times.

    A bar is unique per (symbol, UTC timestamp); multiple instrument IDs for a
    symbol are flagged because concatenating those histories can be misleading.
    An optional explicit expected grid checks coverage without assuming a calendar.
    Interval checks only alignment relative to UTC Unix epoch, not completeness.
    """
    cutoff = utc(as_of) if as_of is not None else None
    if interval is not None and interval <= timedelta(0):
        raise ValueError("interval must be positive")
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    issues: list[Issue] = []
    bars: list[Bar] = []
    seen: set[tuple[str, datetime]] = set()
    valid_keys: set[tuple[str, datetime]] = set()
    last: dict[str, datetime] = {}
    identities: dict[str, str] = {}
    count = 0
    for count, row in enumerate(rows, start=1):
        initial = len(issues)
        symbol = str(row.get("symbol") or "").strip()
        stamp = str(row.get("timestamp") or "")
        def fail(code: str, message: str) -> None:
            issues.append(Issue(code, message, count, symbol or None, stamp or None))
        if not symbol:
            fail("missing_symbol", "symbol is required")
        try:
            t = utc(row.get("timestamp"))
        except (ValueError, TypeError, OverflowError):
            fail("bad_timestamp", "timestamp must be ISO 8601 with a timezone")
            t = None
        prices: dict[str, Decimal] = {}
        for name in ("open", "high", "low", "close", "volume"):
            try:
                prices[name] = number(row.get(name))
            except ValueError:
                fail("bad_number", f"{name} must be a finite decimal")
        if len(prices) == 5:
            o, h, l, c, v = (prices[n] for n in ("open", "high", "low", "close", "volume"))
            if l > min(o, c) or h < max(o, c) or l > h:
                fail("ohlc_inconsistent", "low <= open/close <= high is required")
            if v < 0:
                fail("negative_volume", "volume must not be negative")
            if require_positive_prices and min(o, h, l, c) <= 0:
                fail("nonpositive_price", "positive prices were requested")
        raw_available = row.get("available_at")
        available = None
        if raw_available not in (None, ""):
            try:
                available = utc(raw_available)
            except (ValueError, TypeError, OverflowError):
                fail("bad_availability", "available_at must include a timezone")
        elif require_availability or cutoff is not None:
            fail("missing_availability", "availability evidence is required for point-in-time checks")
        if t is not None:
            if interval is not None and (t - epoch) % interval:
                fail("misaligned_timestamp", "bar close is off the requested UTC epoch grid")
            if available is not None and available < t:
                fail("premature_availability", "availability precedes the bar close")
            if cutoff is not None and (t > cutoff or (available is not None and available > cutoff)):
                fail("lookahead", "observation was not available by the cutoff")
            if symbol:
                key = (symbol, t)
                if key in seen:
                    fail("duplicate_bar", "symbol and UTC timestamp already occurred")
                seen.add(key)
                if symbol in last and t < last[symbol]:
                    fail("out_of_order", "timestamp goes backwards within this symbol")
                last[symbol] = max(t, last.get(symbol, t))
        ident = str(row.get("instrument_id") or "").strip() or None
        if require_instrument_id and not ident:
            fail("missing_instrument_id", "a stable identifier is required")
        if symbol and ident:
            previous = identities.setdefault(symbol, ident)
            if previous != ident:
                fail("identity_conflict", f"symbol also maps to instrument_id {previous!r}")
        if len(issues) == initial and t is not None:
            bars.append(Bar(symbol, t, o, h, l, c, v, available, ident))
            valid_keys.add((symbol, t))
    if expected is not None:
        grid: set[tuple[str, datetime]] = set()
        for symbol_value, timestamp_value in expected:
            if symbol_value is None or not str(symbol_value).strip():
                raise ValueError("expected-grid symbol must not be blank")
            key = (str(symbol_value).strip(), utc(timestamp_value))
            if key in grid:
                raise ValueError(f"duplicate expected-grid observation: {key[0]} {key[1].isoformat()}")
            grid.add(key)
        for s, t in sorted(grid - valid_keys):
            issues.append(Issue("missing_bar", "expected valid observation is absent",
                                symbol=s, timestamp=t.isoformat()))
        for s, t in sorted(valid_keys - grid):
            issues.append(Issue("unexpected_bar", "valid observation is outside the supplied grid",
                                symbol=s, timestamp=t.isoformat()))
    if count == 0:
        issues.append(Issue("empty_input", "no observations"))
    return Report(count, len(bars), issues, bars)


def read_csv(file: TextIO) -> Iterable[Mapping[str, object]]:
    reader = csv.DictReader(file, strict=True)
    if reader.fieldnames is None:
        raise ValueError("missing CSV header")
    if len(reader.fieldnames) != len(set(reader.fieldnames)):
        raise ValueError("duplicate CSV column names")
    missing = set(REQUIRED) - set(reader.fieldnames)
    if missing:
        raise ValueError("missing columns: " + ", ".join(sorted(missing)))
    for row in reader:
        if None in row:
            raise ValueError(f"CSV line {reader.line_num} contains extra fields")
        if any(value is None for value in row.values()):
            raise ValueError(f"CSV line {reader.line_num} contains missing fields")
        yield row


def validate_csv(path: str | Path, **options: object) -> Report:
    with open(path, encoding="utf-8-sig", newline="") as file:
        return validate(read_csv(file), **options)
