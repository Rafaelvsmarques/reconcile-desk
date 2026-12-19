# Executed validation

Python 3.12.16 in the local development environment.

- `python -m unittest discover -s tests -v`: **12 passed, 0 skipped, 0 failures** (observed ~0.157 s).
- `python -m compileall -q reconcile_desk`: exit code 0.

Checks include expected statuses and counts, duplicate ambiguity, exact case-sensitive IDs, strict Decimal/date/ID validation, malformed CSV, invalid manual decisions, unchanged status despite review, formula mitigation, size-limit enforcement, exclusive outputs and end-to-end CLI. All records are synthetic. No production load, financial validity, independent audit, test coverage percentage or remote CI claim is made.
