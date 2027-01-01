# Changelog

## 0.1.1
- Reject malformed CSV quoting and rows with missing or extra fields.
- Validate expected-grid headers and reject duplicate or blank-symbol observations (including timezone-equivalent duplicates).
- Add regression tests and project links to package metadata.

## 0.1.0
- Initial OHLCV CSV validator with decimal parsing, timestamp normalization, duplicate and order diagnostics, point-in-time evidence, identity checks, explicit coverage grid, JSON CLI, synthetic examples and tests.
