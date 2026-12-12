"""Reads a JUnit XML report into one result per test."""

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

REQUIREMENT_PROPERTY = "requirement"


class Outcome(StrEnum):
    # Ordered from best to worst: across suites the worst one wins.
    SKIPPED = "skipped"
    PASSED = "passed"
    FLAKY = "flaky"
    FAILED = "failed"
    ERROR = "error"


@dataclass(frozen=True)
class TestResult:
    __test__ = False  # not a pytest class

    test_id: str
    outcome: Outcome
    requirements: tuple[str, ...]
    message: str = ""
    details: str = ""


class ReportError(Exception):
    """The report cannot be trusted: unreadable, not JUnit, or holding no tests."""


def read_report(path: Path) -> list[TestResult]:
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as error:
        raise ReportError(f"Cannot read {path}: {error}") from error
    if root.tag not in ("testsuites", "testsuite"):
        raise ReportError(f"{path} is not a JUnit report: its root is <{root.tag}>")

    results: dict[str, TestResult] = {}
    for suite in root.iter("testsuite"):
        attempts: dict[str, list[TestResult]] = {}
        for case in suite.findall("testcase"):
            result = _read_case(case)
            attempts.setdefault(result.test_id, []).append(result)
        for test_id, tries in attempts.items():
            result = _settle(tries)
            earlier = results.get(test_id)
            results[test_id] = result if earlier is None else _worst(earlier, result)

    if not results:
        # An empty report usually means the tests never ran; publishing it would hide that.
        raise ReportError(f"{path} holds no tests")
    return list(results.values())


def _read_case(case: ET.Element) -> TestResult:
    outcome, message, details = Outcome.PASSED, "", ""
    for tag, found in (
        ("error", Outcome.ERROR),
        ("failure", Outcome.FAILED),
        ("skipped", Outcome.SKIPPED),
    ):
        element = case.find(tag)
        if element is not None:
            outcome = found
            message, details = element.get("message", ""), (element.text or "").strip()
            break
    requirements = tuple(
        value
        for prop in case.findall("properties/property")
        if prop.get("name") == REQUIREMENT_PROPERTY and (value := prop.get("value", "").strip())
    )
    test_id = f"{case.get('classname', '')}::{case.get('name', '')}"
    return TestResult(test_id, outcome, requirements, message, details)


def _settle(tries: list[TestResult]) -> TestResult:
    """One result for a test listed several times in a suite, which means it was rerun.

    pytest-rerunfailures writes a failed attempt that is being retried as a *passing*
    test case, so a final pass after any earlier entry is a flaky test.
    """
    last = tries[-1]
    if len(tries) > 1 and last.outcome is Outcome.PASSED:
        return TestResult(last.test_id, Outcome.FLAKY, last.requirements)
    return last


def _worst(first: TestResult, second: TestResult) -> TestResult:
    order = list(Outcome)
    return max(first, second, key=lambda result: order.index(result.outcome))
