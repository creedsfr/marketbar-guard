"""CLI returns 0 for clean data, 1 for findings and 2 for input errors."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import timedelta
from .core import validate_csv


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Validate OHLCV CSV without altering source data.")
    p.add_argument("file")
    p.add_argument("--as-of", help="ISO timestamp with timezone; requires availability evidence")
    p.add_argument("--require-availability", action="store_true")
    p.add_argument("--require-instrument-id", action="store_true")
    p.add_argument("--positive-prices", action="store_true")
    p.add_argument("--interval-seconds", type=int, help="UTC epoch alignment, not gap detection")
    p.add_argument("--expected-grid", help="CSV of expected symbol,timestamp observations")
    args = p.parse_args(argv)
    try:
        expected = None
        if args.expected_grid:
            with open(args.expected_grid, encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file, strict=True)
                header = reader.fieldnames
                if not header or not {"symbol", "timestamp"}.issubset(header):
                    raise ValueError("expected grid requires symbol,timestamp columns")
                if len(header) != len(set(header)):
                    raise ValueError("duplicate expected-grid column names")
                expected = []
                for row in reader:
                    if None in row or any(value is None for value in row.values()):
                        raise ValueError(f"expected-grid CSV line {reader.line_num} has wrong field count")
                    expected.append((row["symbol"], row["timestamp"]))
        report = validate_csv(args.file, as_of=args.as_of,
            require_availability=args.require_availability,
            require_instrument_id=args.require_instrument_id,
            require_positive_prices=args.positive_prices,
            interval=timedelta(seconds=args.interval_seconds) if args.interval_seconds is not None else None,
            expected=expected)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, csv.Error) as exc:
        print(f"marketbar-guard: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report.to_dict(), indent=2))
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
