"""Offline tests of adapter contracts; no external provider calls."""
from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch
from marketbar_guard import validate
from examples.integrations import ccxt_rows, pandas_rows, yfinance_rows, calendar_minute_grid, backtrader_feed

D = timedelta(minutes=1)
T = datetime(2026, 1, 2, 14, 30, tzinfo=timezone.utc)
V = [10, 11, 9, 10.5, 120]


class Frame:
    columns = ["Open", "High", "Low", "Close", "Volume"]
    index = [T]
    def itertuples(self, index=False, name=None):
        return iter([tuple(V)])


class Calendar:
    side = "right"
    def session_minutes(self, session):
        return [T + D, T + 2 * D]


class IntegrationTests(TestCase):
    def test_ccxt_close_time(self):
        data = [[int(T.timestamp() * 1000), *V]]
        result = validate(ccxt_rows("DEMO", data, duration=D))
        self.assertTrue(result.ok)
        self.assertEqual(result.bars[0].timestamp, T + D)
        self.assertIsNone(result.bars[0].available_at)

    def test_ccxt_rejects_inexact_timestamp(self):
        with self.assertRaises(ValueError):
            list(ccxt_rows("DEMO", [[1.5, *V]], duration=D))

    def test_pandas_close_label(self):
        result = validate(pandas_rows(Frame(), "DEMO", timestamp_kind="close"))
        self.assertTrue(result.ok)
        self.assertEqual(result.bars[0].timestamp, T)

    def test_pandas_missing_timezone(self):
        frame = Frame()
        frame.index = [T.replace(tzinfo=None)]
        with self.assertRaises(ValueError):
            list(pandas_rows(frame, "DEMO", timestamp_kind="close"))

    def test_duplicate_columns(self):
        frame = Frame()
        frame.columns = ["Open", "open", "Low", "Close", "Volume"]
        with self.assertRaises(ValueError):
            list(pandas_rows(frame, "DEMO", timestamp_kind="close"))

    def test_yfinance_open_label(self):
        result = validate(yfinance_rows(Frame(), "DEMO", duration=D),
                          require_availability=True)
        self.assertFalse(result.ok)
        self.assertEqual(result.issues[0].code, "missing_availability")
        self.assertEqual(list(yfinance_rows(Frame(), "DEMO", duration=D))[0]["timestamp"], T + D)

    def test_calendar_detects_missing(self):
        expected = calendar_minute_grid(Calendar(), "DEMO", "2026-01-02")
        actual = yfinance_rows(Frame(), "DEMO", duration=D)
        result = validate(actual, expected=expected)
        self.assertEqual([i.code for i in result.issues], ["missing_bar"])

    def test_calendar_rejects_wrong_side(self):
        calendar = Calendar()
        calendar.side = "left"
        with self.assertRaises(ValueError):
            calendar_minute_grid(calendar, "DEMO", "2026-01-02")

    def test_backtrader_rejects_before_import(self):
        with self.assertRaisesRegex(ValueError, "data rejected"):
            backtrader_feed(Frame(), "DEMO", timestamp_kind="close", require_availability=True)
