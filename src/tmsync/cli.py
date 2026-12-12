"""Command line.

tmsync trace report.xml --requirements requirements.toml    prints the table, writes nothing
tmsync publish report.xml --product P --version V --build B  records in Kiwi TCMS and Jira
"""

import argparse
import os
import sys
import xmlrpc.client
from collections.abc import Sequence
from pathlib import Path

import httpx

from tmsync import kiwi
from tmsync.bugs import report_failures
from tmsync.jira import Jira, JiraError
from tmsync.redact import redact, redact_result
from tmsync.report import ReportError, TestResult, read_report
from tmsync.trace import read_requirements, render


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tmsync", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    trace = commands.add_parser("trace", help="print the traceability table; writes nothing")
    trace.add_argument("report", type=Path, help="JUnit XML file")
    trace.add_argument("--requirements", type=Path, required=True, help="TOML file")
    publish = commands.add_parser("publish", help="record results in Kiwi TCMS and Jira")
    publish.add_argument("report", type=Path, help="JUnit XML file")
    publish.add_argument("--product", required=True, help="Kiwi product name")
    publish.add_argument("--version", required=True, help="version under test")
    publish.add_argument("--build", required=True, help="CI build id; the same id is one run")
    publish.add_argument("--dry-run", action="store_true", help="read Jira, write nothing")
    publish.add_argument(
        "--open-bugs",
        action="store_true",
        help="open and comment bugs; for main and nightly runs, never for pull requests",
    )
    publish.add_argument(
        "--max-new-bugs",
        type=int,
        default=5,
        help="above this many new failures, open one 'environment broken' bug instead",
    )
    args = parser.parse_args(argv)

    try:
        if args.command == "trace":
            print(render(_results(args.report), read_requirements(args.requirements)))
        else:
            _publish(args)
    except (ReportError, JiraError, ConfigError, OSError, ValueError, xmlrpc.client.Error) as error:
        print(f"tmsync: {redact(str(error), _secrets())}", file=sys.stderr)
        return 2
    return 0


class ConfigError(Exception):
    pass


def _setting(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise ConfigError(f"{name} is not set (see .env.example)")
    return value


def _secrets() -> list[str]:
    return [os.environ.get(name, "") for name in ("JIRA_TOKEN", "KIWI_PASSWORD")]


def _results(report: Path) -> list[TestResult]:
    """Redacted as soon as they are read, so nothing later can send the original text."""
    return [redact_result(result, _secrets()) for result in read_report(report)]


def _publish(args: argparse.Namespace) -> None:
    if args.open_bugs and os.environ.get("GITHUB_EVENT_NAME", "").startswith("pull_request"):
        raise ConfigError("--open-bugs is not allowed on a pull request")
    if args.max_new_bugs < 1:
        raise ConfigError("--max-new-bugs must be at least 1")
    results = _results(args.report)
    url = _setting("JIRA_URL")
    # Credentials travel with every request; plain HTTP is only for a virtual Jira on this machine.
    if not url.startswith(("https://", "http://localhost:", "http://127.0.0.1:")):
        raise ConfigError("JIRA_URL must start with https://")
    auth = (_setting("JIRA_EMAIL"), _setting("JIRA_TOKEN"))
    with httpx.Client(base_url=url, auth=auth, timeout=30) as client:
        jira = Jira(client, _setting("JIRA_PROJECT_KEY"))
        jira.check_sign_in()
        requirements = jira.requirements()
        if args.dry_run:
            print(f"Dry run: would record {len(results)} results in Kiwi TCMS.")
        else:
            rpc = kiwi.connect(
                _setting("KIWI_URL"),
                _setting("KIWI_USER"),
                _setting("KIWI_PASSWORD"),
                os.environ.get("KIWI_CA_FILE"),
            )
            record = kiwi.publish(rpc, results, args.product, args.version, args.build)
            print(
                f"Kiwi run {record.run_id}: {record.written} written, {record.unchanged} unchanged."
            )
        actions = report_failures(
            jira,
            results,
            requirements,
            args.build,
            open_bugs=args.open_bugs,
            dry_run=args.dry_run,
            max_new_bugs=args.max_new_bugs,
        )
    for action in actions:
        print(f"Jira {action.action}: {action.key or '(new)'} for {action.test_id}")
    print()
    print(render(results, requirements, {a.test_id: a.key for a in actions if a.key}))
