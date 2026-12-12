# Planted defects

Control: all 16 named tests pass on the unchanged code. **18 of 18 caught.**

Regenerate with `uv run python scripts/prove_defects.py --report docs`.

| Id | Planted defect | Result |
|---|---|---|
| D01 | An open bug is not looked for: every publish opens another | caught: 2 of 2 named tests failed |
| D02 | The same build comments on the bug again | caught: 2 of 2 named tests failed |
| D03 | Every publish opens a new Kiwi run | caught: 1 of 1 named tests failed |
| D04 | A write is repeated after a gateway error, so it may post twice | caught: 1 of 1 named tests failed |
| D05 | Numbers stay in the fingerprint: a new value is a new bug | caught: 1 of 1 named tests failed |
| D06 | The first result is never sent to Kiwi | caught: 2 of 2 named tests failed |
| D07 | A half-built bug is never finished | caught: 1 of 1 named tests failed |
| D08 | A Kiwi comment is only sent together with a status change | caught: 1 of 1 named tests failed |
| D09 | A rerun test is reported as passed, not flaky | caught: 2 of 2 named tests failed |
| D10 | A report with no tests is accepted | caught: 1 of 1 named tests failed |
| D11 | Results are sent without redaction | caught: 1 of 1 named tests failed |
| D12 | Bearer tokens are not recognised | caught: 1 of 1 named tests failed |
| D13 | A pull request may open bugs | caught: 1 of 1 named tests failed |
| D14 | A flaky test opens a bug | caught: 1 of 1 named tests failed |
| D15 | A dry run creates the bug | caught: 1 of 1 named tests failed |
| D16 | The limit on new bugs is ignored | caught: 1 of 1 named tests failed |
| D17 | Retry-After is ignored | caught: 2 of 2 named tests failed |
| D18 | The sign-in is not checked before publishing | caught: 1 of 1 named tests failed |
