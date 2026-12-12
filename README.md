# test-management-integration

[![CI](https://github.com/pelin-dragos/test-management-integration/actions/workflows/ci.yml/badge.svg)](https://github.com/pelin-dragos/test-management-integration/actions/workflows/ci.yml)

[Test report](https://pelin-dragos.github.io/test-management-integration/) ·
[Traceability page](https://pelin-dragos.github.io/test-management-integration/traceability/)

Publishes CI test results to Kiwi TCMS and Jira. Work in progress: stage 6 (CI) built.

**Limitation:** Playwright writes a test that passed on retry as an ordinary pass in JUnit, so it
is reported as `passed`, not `flaky`.

## Traceability

A test names the requirement it covers, and `tmsync` turns a JUnit report into a table of
requirement, test and result.

```
SAMPLE_BREAK=coupon,flaky uv run pytest -c pyproject.toml --rootdir . sample/tests --reruns 1 --junitxml reports/sample.xml
uv run tmsync trace reports/sample.xml --requirements sample/requirements.toml
```

(In PowerShell: `$env:SAMPLE_BREAK = 'coupon,flaky'` first, then the command without the prefix.)

In pytest the requirement is a marker (`@pytest.mark.requirement("TMS-3")`, see
`sample/conftest.py`); any tool that writes a JUnit property named `requirement` works.

## Publishing

```
uv run --env-file .env tmsync publish reports/sample.xml --product sample-shop --version 1.0 --build 42 --dry-run
uv run --env-file .env tmsync publish reports/sample.xml --product sample-shop --version 1.0 --build 42 --open-bugs
```

Requirements are the stories of the Jira project. Results go to one Kiwi run per build; each
failure has one open bug, linked to its requirement. Sending the same build again changes nothing.
Bugs are written only with `--open-bugs`, which is for main and nightly runs; see
[the rules](docs/stage-4-rules.md). Text is redacted before it is sent.
Settings are in `.env.example`.

## Run

Needs Docker and `uv`.

```
uv run python scripts/kiwi_setup.py          # local Kiwi TCMS at https://localhost:8443
uv run pytest                                # -m "not docker" for the tests that need no Docker
uv run python scripts/prove_defects.py       # plants 18 defects, each must be caught
docker compose down                          # add -v to delete the data
```

Sign in to the local Kiwi with the values in `scripts/kiwi_local.py`. Your browser will warn about
the certificate, which is issued by a throwaway local authority.

Notes: [stage 1](docs/stage-1-spike.md), [stage 2](docs/stage-2-reading.md),
[stage 3](docs/stage-3-publishing.md),
[stage 4](docs/stage-4-rules.md),
[stage 5](docs/stage-5-defects.md),
[stage 6](docs/stage-6-ci.md).
