"""One open bug per failure: create it, or note on it that the failure was seen again."""

from dataclasses import dataclass

from tmsync.fingerprint import LABEL_PREFIX, label
from tmsync.jira import Jira
from tmsync.report import Outcome, TestResult

MARKER_LABEL = LABEL_PREFIX.rstrip("-")
EXCERPT_LENGTH = 4000


@dataclass(frozen=True)
class BugAction:
    test_id: str
    key: str  # empty when a dry run would create the bug
    action: str  # created, commented, unchanged, would create, would comment


def report_failures(
    jira: Jira,
    results: list[TestResult],
    requirements: dict[str, str],
    build: str,
    *,
    dry_run: bool = False,
) -> list[BugAction]:
    actions = []
    marker = f"Build: {build}"
    for result in results:
        if result.outcome not in (Outcome.FAILED, Outcome.ERROR):
            continue
        fingerprint = label(result.test_id, result.message)
        key = jira.open_bug(fingerprint)
        if key is None:
            if dry_run:
                actions.append(BugAction(result.test_id, "", "would create"))
                continue
            key = _create(jira, result, requirements, fingerprint, marker)
            actions.append(BugAction(result.test_id, key, "created"))
        elif jira.mentions(key, marker):
            actions.append(BugAction(result.test_id, key, "unchanged"))
        elif dry_run:
            actions.append(BugAction(result.test_id, key, "would comment"))
        else:
            jira.comment(key, ["Seen again.", marker])
            actions.append(BugAction(result.test_id, key, "commented"))
    return actions


def _create(
    jira: Jira,
    result: TestResult,
    requirements: dict[str, str],
    fingerprint: str,
    marker: str,
) -> str:
    covered = [key for key in result.requirements if key in requirements]
    key = jira.create_bug(
        f"Test failed: {result.test_id}",
        [MARKER_LABEL, fingerprint],
        [
            f"Test: {result.test_id}",
            f"Result: {result.outcome}",
            marker,
            f"Error: {' '.join(result.message.split())[:500]}",
        ],
    )
    if result.details:
        jira.attach(key, "excerpt.txt", result.details[-EXCERPT_LENGTH:])
    for requirement in covered:
        jira.relate(key, requirement)
    return key
