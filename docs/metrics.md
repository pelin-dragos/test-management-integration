# Metrics

Measured on 2026-12-12. Local: Windows 11, Docker 29.9.3. CI: GitHub `ubuntu-latest`.

| Metric | Value |
|---|---|
| Tests | 60 (56 unit, 4 component) |
| Unit tests, local | 10 s |
| Component tests, local | 29 s |
| Full suite, local, Kiwi already running | 37 s |
| Flaky rate | 0 failures in 10 full runs in a row |
| Coverage of `tmsync` | 97% (gate 90%) |
| Planted defects caught | 18 of 18 |
| Kiwi fresh setup, images already pulled | 73 s |
| Clean clone to all tests passed, images already pulled | 119 s |
| CI: lint and types | 13 s |
| CI: tests, per Python version | about 2 min |
| CI: planted defects | 3 min |
| Commit on `main` to published report | about 5 min (one run) |

Ten runs show no flakiness so far, not that there is none.
