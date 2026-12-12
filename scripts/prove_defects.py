"""Proves the tests in both directions.

1. Control: with the code as it is, every test named in the catalogue passes.
2. For each planted defect: change the code, run the tests named for it, require every one to
   fail, and put the code back, whatever happens.

Needs Docker and no uncommitted change in the files it edits. ``--report DIR`` writes the results
to ``DIR/planted-defects.md``.

    uv run python scripts/prove_defects.py [--report docs] [D03 D11 ...]
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from defects.catalogue import CATALOGUE, Defect  # noqa: E402

# A test that fails like this says the planted change broke the code, not that it was noticed.
BROKEN = ("SyntaxError", "IndentationError", "ImportError", "NameError", "UnboundLocalError")


def run(nodes: list[str]) -> dict[str, str]:
    """Each node id mapped to "passed", "failed", "broken", "skipped" or "not run"."""
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "junit.xml"
        subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
             f"--junitxml={report}", *nodes],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )  # fmt: skip
        outcomes: dict[str, str] = {}
        if report.exists():
            for case in ET.parse(report).iter("testcase"):
                node = f"{case.attrib['classname'].replace('.', '/')}.py::{case.attrib['name']}"
                tags = {child.tag for child in case}
                text = " ".join(f"{c.get('message', '')} {c.text or ''}" for c in case)
                outcomes[node] = (
                    "broken" if tags & {"failure", "error"} and any(e in text for e in BROKEN)
                    else "failed" if tags & {"failure", "error"}
                    else "skipped" if "skipped" in tags
                    else "passed"
                )  # fmt: skip
        return {node: outcomes.get(node, "not run") for node in nodes}


def is_clean(defects: list[Defect]) -> bool:
    files = sorted({defect.file for defect in defects})
    status = subprocess.run(
        ["git", "status", "--porcelain", "--", *files],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return not status.stdout.strip()


def prove(defect: Defect) -> tuple[bool, str]:
    path = ROOT / defect.file
    original = path.read_bytes()
    text = original.decode("utf-8").replace("\r\n", "\n")
    if text.count(defect.find) != 1:
        return False, "the change no longer applies to exactly one place"
    try:
        path.write_bytes(text.replace(defect.find, defect.replace).encode("utf-8"))
        outcomes = run(list(defect.caught_by))
    finally:
        path.write_bytes(original)
    # Only a real failure counts: a test that did not run has caught nothing.
    escaped = [f"{node} ({how})" for node, how in outcomes.items() if how != "failed"]
    if escaped:
        return False, "not caught by " + ", ".join(escaped)
    return True, f"{len(outcomes)} of {len(outcomes)} named tests failed"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Prove each planted defect is caught.")
    parser.add_argument("ids", nargs="*", help="defect ids to prove (default: all)")
    parser.add_argument("--report", type=Path, help="directory for planted-defects.md")
    args = parser.parse_args(argv)
    unknown = set(args.ids) - {defect.id for defect in CATALOGUE}
    if unknown:
        parser.error(f"unknown defect ids: {', '.join(sorted(unknown))}")
    defects = [d for d in CATALOGUE if not args.ids or d.id in args.ids]
    if not is_clean(defects):
        print("refusing to run: commit or stash changes to the files defects are planted in")
        return 2

    control = run(sorted({node for defect in defects for node in defect.caught_by}))
    failing = [f"{node}: {how}" for node, how in control.items() if how != "passed"]
    print(f"control: {len(control) - len(failing)} of {len(control)} named tests pass", flush=True)
    if failing:
        print("\n".join(failing))
        return 1

    results = []
    for defect in defects:
        caught, detail = prove(defect)
        results.append((defect, caught, detail))
        print(f"{defect.id} {'CAUGHT' if caught else 'MISSED'}: {detail}", flush=True)
    total = sum(caught for _, caught, _ in results)
    print(f"{total} of {len(results)} planted defects caught")

    if args.report:
        args.report.mkdir(parents=True, exist_ok=True)
        lines = [
            "# Planted defects",
            "",
            f"Control: all {len(control)} named tests pass on the unchanged code. "
            f"**{total} of {len(results)} caught.**",
            "",
            "Regenerate with `uv run python scripts/prove_defects.py --report docs`.",
            "",
            "| Id | Planted defect | Result |",
            "|---|---|---|",
            *[
                f"| {d.id} | {d.what} | {'caught' if caught else 'MISSED'}: {detail} |"
                for d, caught, detail in results
            ],
        ]
        (args.report / "planted-defects.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
        )
    return 0 if total == len(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
