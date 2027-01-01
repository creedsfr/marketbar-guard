import io
import json
import tempfile
import unittest
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr

from marketbar_guard import validate, validate_csv
from marketbar_guard.cli import main
from marketbar_guard.core import read_csv

def row(**updates):
    base = dict(symbol="X", timestamp="2026-01-02T14:31:00Z", open="10",
                high="12", low="9", close="11", volume="200",
                available_at="2026-01-02T14:31:01Z", instrument_id="id-1")
    return base | updates

def codes(report):
    return [i.code for i in report.issues]

class ValidationTests(unittest.TestCase):
    def test_valid(self):
        r = validate([row()])
        self.assertTrue(r.ok)
        self.assertEqual(r.bars[0].close, Decimal("11"))
        self.assertEqual(r.to_dict()["valid_rows"], 1)

    def test_decimal_exactness(self):
        self.assertEqual(validate([row(close="10.000000001")]).bars[0].close,
                         Decimal("10.000000001"))

    def test_invalid_ohlc(self):
        self.assertIn("ohlc_inconsistent", codes(validate([row(high="10")])))

    def test_nonfinite_numbers(self):
        for s in ("", "NaN", "Infinity", None, True):
            with self.subTest(s=s):
                self.assertIn("bad_number", codes(validate([row(volume=s)])))

    def test_negative_volume(self):
        self.assertIn("negative_volume", codes(validate([row(volume="-1")])))

    def test_negative_prices_opt_in(self):
        r = row(open="-5", high="-2", low="-6", close="-3")
        self.assertTrue(validate([r]).ok)
        self.assertIn("nonpositive_price", codes(validate([r], require_positive_prices=True)))

    def test_naive_timestamp(self):
        self.assertIn("bad_timestamp", codes(validate([row(timestamp="2026-01-02T14:31:00")])))

    def test_duplicate_timezone_equivalence(self):
        r = validate([row(), row(timestamp="2026-01-02T09:31:00-05:00")])
        self.assertIn("duplicate_bar", codes(r))

    def test_out_of_order(self):
        r = validate([row(timestamp="2026-01-02T14:32:00Z",
                          available_at="2026-01-02T14:32:01Z"), row()])
        self.assertIn("out_of_order", codes(r))

    def test_multi_symbol(self):
        self.assertTrue(validate([row(), row(symbol="Y", instrument_id="id-2")]).ok)

    def test_lookahead(self):
        self.assertIn("lookahead", codes(validate([row()], as_of="2026-01-02T14:31:00Z")))
        self.assertTrue(validate([row()], as_of="2026-01-02T14:31:01Z").ok)

    def test_missing_availability(self):
        self.assertIn("missing_availability", codes(validate([row(available_at="")],
                      as_of="2026-01-02T16:00:00Z")))

    def test_invalid_availability(self):
        self.assertIn("bad_availability", codes(validate([row(available_at="broken")])))

    def test_premature_availability(self):
        self.assertIn("premature_availability", codes(validate([row(available_at="2026-01-02T14:30:00Z")])))

    def test_identity_conflict(self):
        self.assertIn("identity_conflict", codes(validate([row(),
            row(instrument_id="id-2", timestamp="2026-01-02T14:32:00Z",
                available_at="2026-01-02T14:32:01Z")])))

    def test_missing_instrument_id(self):
        self.assertIn("missing_instrument_id", codes(validate([row(instrument_id="")],
                      require_instrument_id=True)))

    def test_expected_grid(self):
        self.assertIn("missing_bar", codes(validate([row()], expected=[
            ("X", "2026-01-02T14:31:00Z"), ("X", "2026-01-02T14:32:00Z")])))
        self.assertIn("unexpected_bar", codes(validate([row()], expected=[])))

    def test_invalid_bar_does_not_fill_grid(self):
        r = validate([row(high="0")], expected=[("X","2026-01-02T14:31:00Z")])
        self.assertIn("missing_bar", codes(r))

    def test_alignment(self):
        self.assertIn("misaligned_timestamp", codes(validate([row(timestamp="2026-01-02T14:31:01Z")],
                                                              interval=timedelta(minutes=1))))

    def test_bad_interval(self):
        with self.assertRaises(ValueError):
            validate([row()], interval=timedelta(0))

    def test_empty(self):
        self.assertIn("empty_input", codes(validate([])))

    def test_missing_symbol(self):
        self.assertIn("missing_symbol", codes(validate([row(symbol="  ")])))

    def test_input_unchanged(self):
        source = row()
        before = dict(source)
        validate([source])
        self.assertEqual(source, before)

    def test_invalid_csv_schema(self):
        for s in ("symbol,open\nX,1\n", "symbol,symbol,timestamp,open,high,low,close,volume\n"):
            with self.assertRaises(ValueError):
                list(read_csv(io.StringIO(s)))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bars.csv"
            path.write_text("symbol,timestamp,open,high,low,close,volume\nX,2026-01-02T14:31:00Z,10,12,9,11,100\n")
            stream = io.StringIO()
            with redirect_stdout(stream):
                self.assertEqual(main([str(path)]), 0)
            self.assertTrue(json.loads(stream.getvalue())["ok"])
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([str(path), "--require-availability"]), 1)
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(path), "--interval-seconds", "0"]), 2)

    def test_duplicate_expected_grid_utc_equivalence(self):
        with self.assertRaisesRegex(ValueError, "duplicate expected-grid"):
            validate([row()], expected=[("X", "2026-01-02T14:31:00Z"),
                ("X", "2026-01-02T09:31:00-05:00")])

    def test_blank_expected_symbol(self):
        for symbol in ("", " ", None):
            with self.subTest(symbol=symbol), self.assertRaisesRegex(ValueError, "symbol"):
                validate([row()], expected=[(symbol, "2026-01-02T14:31:00Z")])

    def test_csv_wrong_field_count(self):
        header = "symbol,timestamp,open,high,low,close,volume\n"
        for data in ("X,2026-01-02T14:31:00Z,10,12,9,11\n",
                     "X,2026-01-02T14:31:00Z,10,12,9,11,100,extra\n"):
            with self.assertRaises(ValueError):
                list(read_csv(io.StringIO(header + data)))

    def test_malformed_grid_csv_exit_two(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bars.csv"
            path.write_text("symbol,timestamp,open,high,low,close,volume\nX,2026-01-02T14:31:00Z,10,12,9,11,100\n")
            grid = Path(d) / "grid.csv"
            for data in ("symbol\n", "symbol,timestamp,timestamp\n", "symbol,timestamp\nX\n",
                         "symbol,timestamp\nX,2026-01-02T14:31:00Z,extra\n", 'symbol,timestamp\nX,"bad'):
                grid.write_text(data)
                with self.subTest(grid=data), redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
                    self.assertEqual(main([str(path), "--expected-grid", str(grid)]), 2)

    def test_malformed_bars_csv_exit_two(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bars.csv"
            path.write_text('symbol,timestamp,open,high,low,close,volume\nX,"bad')
            with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
                self.assertEqual(main([str(path)]), 2)
