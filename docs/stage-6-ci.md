# Stage 6: CI/CD and report

2026-12-12.

## Pipeline (`.github/workflows/ci.yml`)

| Job | What it does | First run |
|---|---|---|
| Lint and type-check | Ruff and mypy | 13 s |
| Tests (Python 3.12, 3.13, 3.14) | real Kiwi in Docker, virtual Jira, coverage gate (90%) | about 2 min each |
| Planted defects | 18 defects, each must be caught | 3 min |
| Publish report | on `main` only: Allure and the traceability page to GitHub Pages | |

Runs on pull requests, on `main` and nightly. `main` is protected: a pull request with those checks.
No account or token is used. Publishing to a real Jira from CI is not set up.

The first run on `main` published 60 of 60 tests passed.

## Real reports from other runners

**Playwright** (a throwaway spec with one flaky, one failing and one skipped test, two projects):

- the `requirement` annotation arrives as a property, on the skipped test too;
- **a test that passed on retry is written as an ordinary pass**, so `tmsync` reports it as
  `passed`, not `flaky`. JUnit from Playwright does not carry the information. Flaky detection
  works for pytest-rerunfailures only.

**Project 1** (pytest, local reports, read without publishing): the largest has 428 results, all
read. They name no requirement, so nothing is traced. Some of its report files hold no tests
(a test group that selected nothing) and are refused, as intended.
