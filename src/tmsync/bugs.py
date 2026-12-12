"""When a failure becomes a Jira bug, and when it does not.

- Bugs are written only when the run says so (`open_bugs`): main and nightly, not pull requests.
- A flaky test opens nothing.
- One open bug per failure; a done one is never reopened and nothing is ever closed.
- Too many new failures at once are one broken environment, not many bugs.
"""

from dataclasses import dataclass

from tmsync.fingerprint import LABEL_PREFIX, label
from tmsync.jira import Bug, Jira
from tmsync.report import Outcome, TestResult

MARKER_LABEL = LABEL_PREFIX.rstrip("-")
# Set while a bug is being built; a run that stopped half way leaves it for the next one.
INCOMPLETE_LABEL = LABEL_PREFIX + "incomplete"
ENVIRONMENT_LABEL = LABEL_PREFIX + "environment"
EXCERPT_NAME = "excerpt.txt"
EXCERPT_LENGTH = 4000
LISTED_TESTS = 50


@dataclass(frozen=True)
class BugAction:
    test_id: str
    key: str  # empty when there is no bug
    action: str


def report_failures(
    jira: Jira,
    results: list[TestResult],
    requirements: dict[str, str],
    build: str,
    *,
    open_bugs: bool = False,
    dry_run: bool = False,
    max_new_bugs: int = 5,
) -> list[BugAction]:
    failures = [r for r in results if r.outcome in (Outcome.FAILED, Outcome.ERROR)]
    found = [(r, jira.open_bug(label(r.test_id, r.message))) for r in failures]
    new = [result for result, bug in found if bug is None]
    marker = f"Build: {build}"

    actions = []
    for result, bug in found:
        if bug is None:
            continue
        if not open_bugs:
            actions.append(BugAction(result.test_id, bug.key, "exists"))
            continue
        if not dry_run and INCOMPLETE_LABEL in bug.labels:
            _complete(jira, bug, result, requirements)
        actions.append(BugAction(result.test_id, bug.key, _seen(jira, bug.key, marker, dry_run)))

    if not open_bugs:
        actions += [BugAction(r.test_id, "", "not opened") for r in new]
    elif len(new) > max_new_bugs:
        actions += _environment(jira, new, marker, dry_run)
    elif dry_run:
        actions += [BugAction(r.test_id, "", "would create") for r in new]
    else:
        for result in new:
            actions.append(
                BugAction(result.test_id, _create(jira, result, requirements, marker), "created")
            )
    return actions


def _seen(jira: Jira, key: str, marker: str, dry_run: bool) -> str:
    """Note once per build that the failure is still there."""
    if jira.mentions(key, marker):
        return "unchanged"
    if dry_run:
        return "would comment"
    jira.comment(key, ["Seen again.", marker])
    return "commented"


def _environment(jira: Jira, new: list[TestResult], marker: str, dry_run: bool) -> list[BugAction]:
    bug = jira.open_bug(ENVIRONMENT_LABEL)
    if bug is not None:
        key, action = bug.key, _seen(jira, bug.key, marker, dry_run)
    elif dry_run:
        key, action = "", "would create"
    else:
        key = jira.create_bug(
            f"Environment broken: {len(new)} tests failed at once",
            [MARKER_LABEL, ENVIRONMENT_LABEL],
            [
                "Too many new failures in one run to be separate defects.",
                marker,
                *[f"Test: {result.test_id}" for result in new[:LISTED_TESTS]],
            ],
        )
        action = "created"
    return [BugAction(r.test_id, key, f"grouped, {action}") for r in new]


def _create(jira: Jira, result: TestResult, requirements: dict[str, str], marker: str) -> str:
    fingerprint = label(result.test_id, result.message)
    key = jira.create_bug(
        f"Test failed: {result.test_id}",
        [MARKER_LABEL, fingerprint, INCOMPLETE_LABEL],
        [
            f"Test: {result.test_id}",
            f"Result: {result.outcome}",
            marker,
            f"Error: {' '.join(result.message.split())[:500]}",
        ],
    )
    _complete(jira, Bug(key), result, requirements, fresh=True)
    return key


def _complete(
    jira: Jira,
    bug: Bug,
    result: TestResult,
    requirements: dict[str, str],
    *,
    fresh: bool = False,
) -> None:
    """Attach the excerpt and link the requirements, skipping what is already there."""
    files, linked = (set[str](), set[str]()) if fresh else jira.parts(bug.key)
    if result.details and EXCERPT_NAME not in files:
        jira.attach(bug.key, EXCERPT_NAME, result.details[-EXCERPT_LENGTH:])
    for requirement in result.requirements:
        if requirement in requirements and requirement not in linked:
            jira.relate(bug.key, requirement)
    jira.remove_label(bug.key, INCOMPLETE_LABEL)
