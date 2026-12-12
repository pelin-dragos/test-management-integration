# test-management-integration

Publishes CI test results to Kiwi TCMS and Jira. Work in progress: stage 1 (foundation and spike) built.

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
