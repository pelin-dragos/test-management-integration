# test-management-integration

Publishes CI test results to Kiwi TCMS and Jira. Work in progress: stage 2 (reading results and tracing them to requirements) built.
Nothing is published to Kiwi TCMS or Jira yet.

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

## Run

Needs Docker and `uv`.

```
uv run python scripts/kiwi_setup.py          # local Kiwi TCMS at https://localhost:8443
uv run python scripts/spike_kiwi_plugin.py   # what the official JUnit plugin does
uv run --env-file .env python scripts/spike_jira.py   # needs .env, see .env.example
uv run pytest
docker compose down                          # add -v to delete the data
```

Sign in to the local Kiwi with the values in `scripts/kiwi_local.py`. Your browser will warn about
the certificate, which is issued by a throwaway local authority.

Findings: [docs/stage-1-spike.md](docs/stage-1-spike.md).
