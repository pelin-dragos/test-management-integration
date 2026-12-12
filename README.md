# test-management-integration

[![CI](https://github.com/pelin-dragos/test-management-integration/actions/workflows/ci.yml/badge.svg)](https://github.com/pelin-dragos/test-management-integration/actions/workflows/ci.yml)

`tmsync` takes the JUnit report of a CI run and records it where a team works: results in
**Kiwi TCMS**, bugs in **Jira**, and a table of **requirement → test → result → bug**. Sending the
same report twice changes nothing, and the same failure never gets a second open bug.

[Test report](https://pelin-dragos.github.io/test-management-integration/) ·
[Traceability page](https://pelin-dragos.github.io/test-management-integration/traceability/)

## Try it

Needs Docker and [uv](https://docs.astral.sh/uv/). No account and no token.

```
git clone https://github.com/pelin-dragos/test-management-integration
cd test-management-integration
uv run pytest
```

This starts a real Kiwi TCMS and a virtual Jira in containers and runs every test. The first run
also downloads the images (about 2 GB). `docker compose down -v` removes Kiwi and its data.

## What it does

A test names the requirement it covers:

```python
@pytest.mark.requirement("TMS-3")
def test_coupon_lowers_the_amount() -> None:
    assert apply_coupon(200, 10) == 180
```

(see `sample/conftest.py`; any tool that writes a JUnit property named `requirement` works). Then:

```
uv run tmsync trace report.xml --requirements sample/requirements.toml   # prints, writes nothing
uv run --env-file .env tmsync publish report.xml --product shop --version 1.0 --build 42 --open-bugs
```

| Publishing | Kiwi TCMS | Jira |
|---|---|---|
| first time for a build | one run, one result per test | one bug per new failure, with the excerpt, linked to its requirement |
| same build again | nothing changes | nothing changes |
| a later build, still failing | a new run | a comment on the existing bug |

`publish` needs a Jira Cloud project and the settings in [`.env.example`](.env.example). The
requirements are that project's stories.

### Rules

- Bugs are written only with `--open-bugs`, meant for main and nightly runs; a GitHub pull request
  is refused.
- A flaky test opens no bug.
- More than five new failures at once open one "Environment broken" bug.
- The tool never closes a bug.
- Results are redacted before they are sent. This recognises patterns; it cannot promise to catch
  every secret.

Details in [the rules](docs/stage-4-rules.md).

## How it is tested

```
report.xml ──> tmsync ──> Kiwi TCMS   (real, in Docker)
                     └──> Jira        (WireMock, serving answers recorded once from a real site)
```

| Level | Tests | Time | What they cover |
|---|---|---|---|
| Unit | 56 | 10 s | reading reports, rules, redaction, retries |
| Component | 4 | 29 s | the command against real Kiwi and virtual Jira |
| [Planted defects](docs/planted-defects.md) | 18 defects | 3 min in CI | that the tests can fail: all 18 caught |

`uv run python scripts/prove_defects.py` repeats the last one. More in
[the test strategy](docs/test-strategy.md) and [the metrics](docs/metrics.md).

### Reading the report

The [Allure report](https://pelin-dragos.github.io/test-management-integration/) shows the tool's
own tests. The [traceability page](https://pelin-dragos.github.io/test-management-integration/traceability/)
shows the sample suite with two faults switched on, so one requirement is `failed`, one `flaky`
and one has `no test`: that is the point of the page, not a broken build.

## What it does not do, and why

- **Playwright flaky tests look like passes.** Playwright writes a test that passed on retry as an
  ordinary pass, so it is recorded as `passed`. Flaky detection works with pytest-rerunfailures.
- **The virtual Jira can go out of date.** It proves the tool against answers Jira gave once;
  `scripts/record_jira.py` records them again.
- **One publishing job at a time.** Two at once can both create a bug.
- No Xray or TestRail, no two-way sync, no closing of bugs, no web interface.

## Layout

| Path | Holds |
|---|---|
| `src/tmsync/` | the tool |
| `sample/` | a tiny shop whose tests produce real reports |
| `tests/`, `defects/` | the tests and the planted defects |
| `scripts/` | Kiwi setup, recording, the defect proof, the traceability page |
| `docs/` | [strategy](docs/test-strategy.md), [decisions](docs/adr/), [metrics](docs/metrics.md), stage notes |

MIT licence. See [CONTRIBUTING](CONTRIBUTING.md).
