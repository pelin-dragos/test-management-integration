"""Builds the requirement -> test -> result table."""

import re
import tomllib
from pathlib import Path

from tmsync.report import Outcome, TestResult


def read_requirements(path: Path) -> dict[str, str]:
    """Requirement key -> title, from the `[requirements]` table of a TOML file."""
    with path.open("rb") as file:
        table = tomllib.load(file).get("requirements")
    if not isinstance(table, dict) or not table:
        raise ValueError(f"{path} has no [requirements] table")
    return {str(key): str(title) for key, title in table.items()}


def status(tests: list[TestResult]) -> str:
    """What can honestly be said about a requirement from the tests that name it."""
    outcomes = {test.outcome for test in tests}
    if not outcomes:
        return "no test"
    if outcomes & {Outcome.FAILED, Outcome.ERROR}:
        return "failed"
    if Outcome.FLAKY in outcomes:
        return "flaky"
    if outcomes == {Outcome.SKIPPED}:
        return "not run"
    return "partly run" if Outcome.SKIPPED in outcomes else "passed"


def _natural(key: str) -> list[tuple[int, str]]:
    """Sorts TMS-2 before TMS-10."""
    return [(int(part), "") if part.isdigit() else (0, part) for part in re.split(r"(\d+)", key)]


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def _row(*cells: str) -> str:
    return "| " + " | ".join(_cell(cell) for cell in cells) + " |"


def render(
    results: list[TestResult],
    requirements: dict[str, str],
    bugs: dict[str, str] | None = None,
) -> str:
    """The traceability report, as Markdown. `bugs` maps a test id to its bug key."""
    bugs = bugs or {}
    lines = [
        "| Requirement | Title | Status | Test | Result | Bug |",
        "|---|---|---|---|---|---|",
    ]
    for key in sorted(requirements, key=_natural):
        tests = [result for result in results if key in result.requirements]
        head = (key, requirements[key], status(tests))
        if not tests:
            lines.append(_row(*head, "-", "-", "-"))
        for test in tests:
            lines.append(_row(*head, test.test_id, test.outcome, bugs.get(test.test_id, "-")))

    untraced = [result for result in results if not result.requirements]
    if untraced:
        lines += ["", "## Tests without a requirement", ""]
        lines += [f"- {test.test_id}: {test.outcome}" for test in untraced]

    unknown = [
        (key, test.test_id)
        for test in results
        for key in test.requirements
        if key not in requirements
    ]
    if unknown:
        lines += ["", "## Unknown requirement keys (a typo, or a missing requirement)", ""]
        lines += [f"- {key}, named by {test_id}" for key, test_id in unknown]
    return "\n".join(lines)
