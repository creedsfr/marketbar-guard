# Validation

Local release checks on Python 3.12:
- 25 unit tests passed.
- Built a wheel using the local build backend; installed it in a clean virtual environment.
- The clean example passed with exit code 0 and exactly two valid rows.
- The deliberately broken example returned exit code 1 and diagnostic findings.

The CI configuration targets Python 3.10–3.13; remote CI has not run yet. The validation does not establish correctness of third-party source data.
