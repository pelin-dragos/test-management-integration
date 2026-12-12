"""Planted defects: one small change each to the publisher, and the tests that must fail.

A test that has never failed proves nothing. ``scripts/prove_defects.py`` plants each defect in
turn, runs the tests named for it, requires every one of them to fail, and puts the code back.
"""

from __future__ import annotations

from dataclasses import dataclass

BUGS = "tests/test_bugs.py::"
SAFETY = "tests/test_safety.py::"
COMPONENT = "tests/test_component.py::"
REPORT = "tests/test_report.py::"

ONCE = BUGS + "test_one_bug_per_failure_however_often_it_is_published"
TWICE = COMPONENT + "test_publishing_twice_changes_nothing"


@dataclass(frozen=True)
class Defect:
    id: str
    what: str
    file: str
    find: str  # must occur exactly once in ``file``
    replace: str
    caught_by: tuple[str, ...]  # pytest node ids that must fail


CATALOGUE = (
    # A second bug, comment, run or request.
    Defect("D01", "An open bug is not looked for: every publish opens another",
           "src/tmsync/bugs.py",
           "found = [(r, jira.open_bug(label(r.test_id, r.message))) for r in failures]",
           "found = [(r, None) for r in failures]",
           (ONCE, TWICE)),
    Defect("D02", "The same build comments on the bug again",
           "src/tmsync/bugs.py",
           "if jira.mentions(key, marker):", "if False:",
           (ONCE, TWICE)),
    Defect("D03", "Every publish opens a new Kiwi run",
           "src/tmsync/kiwi.py",
           "    if runs:\n", "    if False:\n",
           (TWICE,)),
    Defect("D04", "A write is repeated after a gateway error, so it may post twice",
           "src/tmsync/jira.py",
           "not (reading and response.status_code in (502, 503, 504))",
           "not (response.status_code in (502, 503, 504))",
           (SAFETY + "test_repeats_a_read_but_not_a_write_after_a_gateway_error",)),
    Defect("D05", "Numbers stay in the fingerprint: a new value is a new bug",
           "src/tmsync/fingerprint.py",
           r'(re.compile(r"\d+"), "<n>"),', r'(re.compile(r"(?!)"), "<n>"),',
           (BUGS + "test_fingerprint_ignores_what_changes_between_runs",)),
    # Something lost.
    Defect("D06", "The first result is never sent to Kiwi",
           "src/tmsync/kiwi.py",
           "for result in results:\n        case_id", "for result in results[1:]:\n        case_id",
           (TWICE, COMPONENT + "test_a_comment_lost_half_way_is_added_by_the_next_run")),
    Defect("D07", "A half-built bug is never finished",
           "src/tmsync/bugs.py",
           "if not dry_run and INCOMPLETE_LABEL in bug.labels:", "if False:",
           (BUGS + "test_a_half_built_bug_is_finished_by_the_next_run",)),
    Defect("D08", "A Kiwi comment is only sent together with a status change",
           "src/tmsync/kiwi.py",
           "        if note:\n", '        if note and execution["status"] != status:\n',
           (COMPONENT + "test_a_comment_lost_half_way_is_added_by_the_next_run",)),
    Defect("D09", "A rerun test is reported as passed, not flaky",
           "src/tmsync/report.py",
           "if len(tries) > 1 and", "if len(tries) > 99 and",
           (REPORT + "test_reads_a_real_pytest_report_with_reruns",
            REPORT + "test_the_sample_suite_writes_what_the_parser_reads")),
    Defect("D10", "A report with no tests is accepted",
           "src/tmsync/report.py",
           "if not results:", "if False:",
           (REPORT + "test_refuses_a_report_it_cannot_trust[<testsuite/>-holds no tests]",)),
    # Something written that must not be.
    Defect("D11", "Results are sent without redaction",
           "src/tmsync/cli.py",
           "return [redact_result(result, _secrets()) for result in read_report(report)]",
           "return read_report(report)",
           (COMPONENT + "test_a_secret_in_a_failure_reaches_neither_tool",)),
    Defect("D12", "Bearer tokens are not recognised",
           "src/tmsync/redact.py",
           r"\b(bearer|basic)\s+", r"\b(basic)\s+",
           (SAFETY + "test_redacts[bearer]",)),
    Defect("D13", "A pull request may open bugs",
           "src/tmsync/cli.py",
           '.startswith("pull_request")', '.startswith("never")',
           (SAFETY + "test_the_command_refuses"
            "[pull_request-flags0-not allowed on a pull request]",)),
    Defect("D14", "A flaky test opens a bug",
           "src/tmsync/bugs.py",
           "(Outcome.FAILED, Outcome.ERROR)]", "(Outcome.FAILED, Outcome.ERROR, Outcome.FLAKY)]",
           (ONCE,)),
    Defect("D15", "A dry run creates the bug",
           "src/tmsync/bugs.py",
           "    elif dry_run:\n        actions +=", "    elif False:\n        actions +=",
           (ONCE,)),
    Defect("D16", "The limit on new bugs is ignored",
           "src/tmsync/bugs.py",
           "elif len(new) > max_new_bugs:", "elif False:",
           (BUGS + "test_many_new_failures_are_one_broken_environment",)),
    # Behaviour towards Jira.
    Defect("D17", "Retry-After is ignored",
           "src/tmsync/jira.py",
           "wait = float(header) if header.isdigit() else float(2**attempt)",
           "wait = float(2**attempt)",
           (SAFETY + "test_waits_as_long_as_jira_asks", SAFETY + "test_does_not_wait_an_hour")),
    Defect("D18", "The sign-in is not checked before publishing",
           "src/tmsync/cli.py",
           "        jira.check_sign_in()\n", "",
           (COMPONENT + "test_a_refused_sign_in_stops_before_anything_is_written",)),
)  # fmt: skip
