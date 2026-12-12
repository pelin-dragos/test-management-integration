from trace_page import page

from tmsync.report import Outcome, TestResult


def test_names_from_a_report_cannot_inject_markup() -> None:
    result = TestResult("c::t[<script>]", Outcome.FAILED, ("DEMO-1",))
    html = page([result], {"DEMO-1": "a <b> title", "DEMO-2": "uncovered"})
    assert "<script>" not in html
    assert "a &lt;b&gt; title" in html
    assert "<td>failed</td>" in html
    assert "<td>no test</td><td>-</td>" in html
