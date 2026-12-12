# Contributing

```
uv sync
uv run pre-commit install
uv run ruff check . && uv run ruff format --check . && uv run mypy
uv run pytest --cov
uv run python scripts/prove_defects.py   # needs the source files committed
```

- Work on a branch; `main` takes pull requests with green checks.
- Commit messages follow Conventional Commits.
- A new rule needs a test and a planted defect that the test catches.
- No real tokens, names or addresses in code, tests or recorded answers.
- The Kiwi, MariaDB and WireMock images are pinned by digest and updated by hand.
