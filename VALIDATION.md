# Validation

Local checks for v0.1.1 on Python 3.12:
- 30 unit tests passed, including five regression tests for malformed CSV and expected grids.
- Built a dependency-free wheel with the local build backend.
- The clean synthetic example returned exit code 0 and exactly two valid rows.
- The deliberately broken synthetic example returned exit code 1 and four diagnostic findings.
- CI is configured for Python 3.10–3.13; see the [Actions page](https://github.com/creedsfr/marketbar-guard/actions) for remote results.

The validation does not establish correctness of third-party source data.
