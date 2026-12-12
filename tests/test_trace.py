from pathlib import Path

import pytest

from tmsync.cli import main
from tmsync.report import Outcome, TestResult
from tmsync.trace import read_requirements, render, status

ROOT = Path(__file__).resolve().parent.parent
RERUN_REPORT = str(ROOT / "tests" / "data" / "pytest_rerun.xml")
REQUIREMENTS = str(ROOT / "sample" / "requirements.toml")


def result(outcome: Outcome, *requirements: str, test_id: str = "c::t") -> TestResult:
    return TestResult(test_id, outcome, requirements)


@pytest.mark.parametrize(
    ("outcomes", "expected"),
    [
        ([], "no test"),
        ([Outcome.PASSED], "passed"),
        ([Outcome.PASSED, Outcome.SKIPPED], "partly run"),
        ([Outcome.SKIPPED], "not run"),
        ([Outcome.PASSED, Outcome.FLAKY], "flaky"),
        ([Outcome.FLAKY, Outcome.FAILED], "failed"),
        ([Outcome.PASSED, Outcome.ERROR], "failed"),
    ],
)
def test_requirement_status(outcomes: list[Outcome], expected: str) -> None:
    assert status([result(outcome) for outcome in outcomes]) == expected


def test_shows_uncovered_untraced_and_unknown() -> None:
    table = render(
        [result(Outcome.PASSED, "DEMO-99"), result(Outcome.PASSED, test_id="c::lonely")],
        {"DEMO-10": "ten", "DEMO-2": "two | with a pipe"},
    )
    assert table.index("DEMO-2 ") < table.index("DEMO-10 ")
    assert "two \\| with a pipe | no test" in table
    assert "- c::lonely: passed" in table
    assert "- DEMO-99, named by c::t" in table


def test_refuses_a_file_without_requirements(tmp_path: Path) -> None:
    path = tmp_path / "r.toml"
    path.write_text("[other]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no \\[requirements\\] table"):
        read_requirements(path)


def test_command_prints_the_table(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["trace", RERUN_REPORT, "--requirements", REQUIREMENTS]) == 0
    assert "| TMS-5 | Orders of 100 or more ship for free | no test |" in capsys.readouterr().out


def test_command_fails_on_a_missing_report(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["trace", "no-such.xml", "--requirements", REQUIREMENTS]) == 2
    assert "Cannot read" in capsys.readouterr().err
