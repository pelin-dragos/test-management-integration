"""The traceability table as a static page, for the published report.

uv run python scripts/trace_page.py report.xml requirements.toml page.html
"""

import sys
from html import escape
from pathlib import Path

from tmsync.redact import redact_result
from tmsync.report import TestResult, read_report
from tmsync.trace import read_requirements, status

STYLE = """
body { font: 16px/1.5 system-ui, sans-serif; margin: 2rem auto; max-width: 60rem; padding: 0 1rem; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #888; padding: .4rem .6rem; text-align: left; vertical-align: top; }
caption { text-align: left; margin-bottom: .5rem; }
code { overflow-wrap: anywhere; }
@media (prefers-color-scheme: dark) { body { background: #111; color: #eee; } a { color: #9cf; } }
"""


def page(results: list[TestResult], requirements: dict[str, str]) -> str:
    rows = []
    for key, title in requirements.items():
        tests = [result for result in results if key in result.requirements]
        listed = "<br>".join(
            f"<code>{escape(test.test_id)}</code>: {escape(test.outcome)}" for test in tests
        )
        rows.append(
            f'<tr><th scope="row">{escape(key)}</th><td>{escape(title)}</td>'
            f"<td>{status(tests)}</td><td>{listed or '-'}</td></tr>"
        )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Traceability: requirement, test, result</title>
<style>{STYLE}</style>
</head>
<body>
<main>
<h1>Traceability</h1>
<p>From the sample suite, with two faults switched on on purpose. All data is invented.
<a href="../">Test report</a></p>
<table>
<caption>Which requirement is covered, by which test, with what result</caption>
<thead><tr><th scope="col">Requirement</th><th scope="col">Title</th>
<th scope="col">Status</th><th scope="col">Tests</th></tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table>
</main>
</body>
</html>
"""


def main(argv: list[str]) -> None:
    report, requirements, target = (Path(argument) for argument in argv)
    results = [redact_result(result) for result in read_report(report)]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page(results, read_requirements(requirements)), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
