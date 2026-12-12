"""Command line: `tmsync trace report.xml --requirements requirements.toml`."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from tmsync.report import ReportError, read_report
from tmsync.trace import read_requirements, render


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tmsync", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    trace = commands.add_parser("trace", help="print the traceability table; writes nothing")
    trace.add_argument("report", type=Path, help="JUnit XML file")
    trace.add_argument("--requirements", type=Path, required=True, help="TOML file")
    args = parser.parse_args(argv)

    try:
        table = render(read_report(args.report), read_requirements(args.requirements))
    except (ReportError, OSError, ValueError) as error:
        print(f"tmsync: {error}", file=sys.stderr)
        return 2
    print(table)
    return 0
