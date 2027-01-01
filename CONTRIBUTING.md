# Contributing

Please open an issue describing the data quality failure, expected behavior and a small synthetic reproduction.
Never attach credentials, licensed market data or identifying information.

1. Fork and branch from the current default branch.
2. Add a focused test that reproduces the bug.
3. Run the unit test suite and the CLI demo.
4. Open a pull request describing the behavior change and limitations.

Useful starter tasks:
- Add optional per-instrument interval policies with tests.
- Add CSV streaming mode with explicit memory guarantees.
- Support a calendar adapter interface using synthetic calendar fixtures.
- Document differences between session-aligned and UTC-aligned intervals.
- Improve machine-readable schema for findings without breaking existing callers.

We prefer substantive changes, reproducible tests and respectful review. Do not file artificial pull requests, flood maintainers or upload files just to increase contribution statistics.
