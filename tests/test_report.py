import os
import subprocess
import sys
from pathlib import Path

import pytest

from tmsync.report import Outcome, ReportError, read_report

ROOT = Path(__file__).resolve().parent.parent
RERUN_REPORT = ROOT / "tests" / "data" / "pytest_rerun.xml"


def outcomes(path: Path) -> dict[str, Outcome]:
    return {result.test_id.split("::")[1]: result.outcome for result in read_report(path)}


def write(tmp_path: Path, xml: str) -> Path:
    path = tmp_path / "report.xml"
    path.write_text(xml, encoding="utf-8")
    return path


def suite(*cases: str) -> str:
    return f"<testsuite>{''.join(cases)}</testsuite>"


def case(inner: str = "", name: str = "t") -> str:
    return f'<testcase classname="c" name="{name}">{inner}</testcase>'


def test_reads_a_real_pytest_report_with_reruns() -> None:
    assert outcomes(RERUN_REPORT) == {
        "test_total_adds_every_item": Outcome.FAILED,
        "test_total_of_an_empty_cart_is_zero": Outcome.PASSED,
        "test_coupon_lowers_the_amount": Outcome.FAILED,
        "test_coupon_above_100_percent_is_refused": Outcome.PASSED,
        "test_stock_service_answers": Outcome.FLAKY,
        "test_stock_is_reserved_at_checkout": Outcome.SKIPPED,
        "test_amounts_stay_whole_numbers": Outcome.PASSED,
    }


def test_keeps_requirement_and_failure_text() -> None:
    failed = read_report(RERUN_REPORT)[0]
    assert failed.requirements == ("TMS-2",)
    assert failed.message.startswith("assert 10 == 15")
    assert "test_shop.py:9: AssertionError" in failed.details


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ("", "<failure/>", Outcome.FAILED),
        ("<failure/>", "", Outcome.FAILED),
        ("", "<skipped/>", Outcome.PASSED),
        ("<failure/>", "<error/>", Outcome.ERROR),
    ],
)
def test_the_same_test_in_two_suites_keeps_the_worst(
    tmp_path: Path, first: str, second: str, expected: Outcome
) -> None:
    # For example one browser per suite: a pass in one does not make the other flaky.
    xml = f"<testsuites>{suite(case(first))}{suite(case(second))}</testsuites>"
    assert outcomes(write(tmp_path, xml)) == {"t": expected}


@pytest.mark.parametrize(
    ("xml", "message"),
    [
        ("<testsuite/>", "holds no tests"),
        ("<html/>", "not a JUnit report"),
        ("<testsuite>", "Cannot read"),
    ],
)
def test_refuses_a_report_it_cannot_trust(tmp_path: Path, xml: str, message: str) -> None:
    with pytest.raises(ReportError, match=message):
        read_report(write(tmp_path, xml))


def test_the_sample_suite_writes_what_the_parser_reads(tmp_path: Path) -> None:
    """End to end: markers become properties, including on a skipped test."""
    report = tmp_path / "sample.xml"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-c",
            "pyproject.toml",
            "--rootdir",
            ".",
            "sample/tests",
            "--reruns",
            "1",
            f"--junitxml={report}",
            f"--basetemp={tmp_path / 'base'}",
            "-p",
            "no:cacheprovider",
            "-q",
        ],
        cwd=ROOT,
        env=os.environ | {"SAMPLE_BREAK": "coupon,flaky"},
        capture_output=True,
        check=False,  # one test is meant to fail
    )
    results = {result.test_id.split("::")[1]: result for result in read_report(report)}
    assert results["test_coupon_lowers_the_amount"].outcome is Outcome.FAILED
    assert results["test_stock_service_answers"].outcome is Outcome.FLAKY
    assert results["test_stock_is_reserved_at_checkout"].requirements == ("TMS-4",)
