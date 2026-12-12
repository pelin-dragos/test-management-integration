import httpx
import pytest

from tmsync.bugs import ENVIRONMENT_LABEL, INCOMPLETE_LABEL, report_failures
from tmsync.fingerprint import label, normalise
from tmsync.jira import Bug, Jira, JiraError
from tmsync.kiwi import case_summary, connect
from tmsync.report import Outcome, TestResult

REQUIREMENTS = {"DEMO-1": "a requirement"}
FAILURE = TestResult("c::t", Outcome.FAILED, ("DEMO-1", "DEMO-404"), "assert 1 == 2", "trace")


class FakeJira:
    """A Jira that remembers, so that a second publish sees the first one."""

    def __init__(self) -> None:
        self.labels: dict[str, list[str]] = {}  # key -> labels
        self.lines: dict[str, list[str]] = {}
        self.links: list[tuple[str, str]] = []
        self.attached: list[tuple[str, str]] = []
        self.writes = 0
        self.break_linking = False

    def open_bug(self, label: str) -> Bug | None:
        return next((Bug(k, tuple(v)) for k, v in self.labels.items() if label in v), None)

    def mentions(self, key: str, line: str) -> bool:
        return line in self.lines[key]

    def create_bug(self, summary: str, labels: list[str], lines: list[str]) -> str:
        key = f"DEMO-{len(self.labels) + 2}"
        self.labels[key] = list(labels)
        self.lines[key] = list(lines)
        self.writes += 1
        return key

    def attach(self, key: str, filename: str, content: str) -> None:
        self.attached.append((key, filename))

    def relate(self, bug: str, requirement: str) -> None:
        if self.break_linking:
            raise JiraError("Jira answered 500 to POST /rest/api/3/issueLink", 500)
        self.links.append((bug, requirement))

    def parts(self, key: str) -> tuple[set[str], set[str]]:
        files = {name for owner, name in self.attached if owner == key}
        return files, {requirement for bug, requirement in self.links if bug == key}

    def remove_label(self, key: str, label: str) -> None:
        self.labels[key].remove(label)

    def comment(self, key: str, lines: list[str]) -> None:
        self.lines[key] += lines
        self.writes += 1


def publish(
    jira: FakeJira,
    build: str,
    results: list[TestResult] | None = None,
    *,
    open_bugs: bool = True,
    dry_run: bool = False,
    max_new_bugs: int = 5,
) -> list[str]:
    passed = TestResult("c::ok", Outcome.PASSED, ())
    flaky = TestResult("c::shaky", Outcome.FLAKY, ())
    actions = report_failures(
        jira,  # type: ignore[arg-type]
        [FAILURE, passed, flaky] if results is None else results,
        REQUIREMENTS,
        build,
        open_bugs=open_bugs,
        dry_run=dry_run,
        max_new_bugs=max_new_bugs,
    )
    return [action.action for action in actions]


def failures(count: int) -> list[TestResult]:
    return [TestResult(f"c::t{n}", Outcome.FAILED, ("DEMO-1",), "boom") for n in range(count)]


def test_one_bug_per_failure_however_often_it_is_published() -> None:
    jira = FakeJira()
    assert publish(jira, "1", dry_run=True) == ["would create"]
    assert jira.writes == 0
    assert publish(jira, "1") == ["created"]
    assert publish(jira, "1") == ["unchanged"]
    assert publish(jira, "2", dry_run=True) == ["would comment"]
    assert publish(jira, "2") == ["commented"]
    assert publish(jira, "2") == ["unchanged"]
    assert jira.writes == 2
    assert jira.links == [("DEMO-2", "DEMO-1")]  # the unknown key is not linked
    assert jira.attached == [("DEMO-2", "excerpt.txt")]
    assert INCOMPLETE_LABEL not in jira.labels["DEMO-2"]


def test_without_open_bugs_nothing_is_written() -> None:
    jira = FakeJira()
    assert publish(jira, "1", open_bugs=False) == ["not opened"]
    assert jira.writes == 0
    publish(jira, "1")
    assert publish(jira, "2", open_bugs=False) == ["exists"]
    assert jira.writes == 1


def test_many_new_failures_are_one_broken_environment() -> None:
    jira = FakeJira()
    assert (
        publish(jira, "1", failures(3), max_new_bugs=2, dry_run=True)
        == ["grouped, would create"] * 3
    )
    assert publish(jira, "1", failures(3), max_new_bugs=2) == ["grouped, created"] * 3
    assert publish(jira, "1", failures(3), max_new_bugs=2) == ["grouped, unchanged"] * 3
    assert publish(jira, "2", failures(3), max_new_bugs=2) == ["grouped, commented"] * 3
    assert list(jira.labels.values()) == [["tmsync", ENVIRONMENT_LABEL]]


def test_failures_that_already_have_a_bug_do_not_count_towards_the_limit() -> None:
    jira = FakeJira()
    publish(jira, "1", failures(2), max_new_bugs=2)
    assert publish(jira, "2", failures(4), max_new_bugs=2) == [
        "commented", "commented", "created", "created",
    ]  # fmt: skip


def test_a_half_built_bug_is_finished_by_the_next_run() -> None:
    jira = FakeJira()
    jira.break_linking = True
    with pytest.raises(JiraError):
        publish(jira, "1")
    assert INCOMPLETE_LABEL in jira.labels["DEMO-2"]
    jira.break_linking = False
    assert publish(jira, "1") == ["unchanged"]
    assert jira.links == [("DEMO-2", "DEMO-1")]
    assert len(jira.attached) == 1  # attached before the break, so not again
    assert INCOMPLETE_LABEL not in jira.labels["DEMO-2"]


def test_fingerprint_ignores_what_changes_between_runs() -> None:
    first = "Order 8123 failed at 0x7f3a in C:\\tmp\\run1\\shop.py\nmore"
    second = "order 9 failed at 0xbeef in /home/ci/work/shop.py"
    assert normalise(first) == normalise(second) == "order <n> failed at <address> in <path>"
    assert label("c::t", first) == label("c::t", second)
    assert label("c::other", first) != label("c::t", first)
    assert label("c::t", "another error") != label("c::t", first)


def test_a_long_test_id_is_shortened_without_colliding() -> None:
    first, second = "x" * 300, "x" * 299 + "y"
    assert len(case_summary(first)) == 255
    assert case_summary(first) != case_summary(second)


def test_kiwi_needs_https() -> None:
    with pytest.raises(ValueError, match="https"):
        connect("http://kiwi.test/xml-rpc/", "u", "p")


def jira_answering(handler: httpx.MockTransport) -> Jira:
    return Jira(httpx.Client(base_url="https://jira.test", transport=handler), "DEMO")


def test_a_refused_token_is_explained_but_other_errors_are_not_blamed_on_it() -> None:
    refused = jira_answering(httpx.MockTransport(lambda request: httpx.Response(401)))
    with pytest.raises(JiraError, match="without scopes"):
        refused.check_sign_in()
    down = jira_answering(httpx.MockTransport(lambda request: httpx.Response(503)))
    with pytest.raises(JiraError) as error:
        down.check_sign_in()
    assert "scopes" not in str(error.value)


def test_search_follows_every_page() -> None:
    def page(request: httpx.Request) -> httpx.Response:
        second = b"nextPageToken" in request.content
        issue = {"key": f"DEMO-{2 if second else 1}", "fields": {"summary": "s"}}
        more = {} if second else {"nextPageToken": "next"}
        return httpx.Response(200, json={"issues": [issue], **more})

    assert list(jira_answering(httpx.MockTransport(page)).requirements()) == ["DEMO-1", "DEMO-2"]


def test_the_project_key_cannot_change_the_query() -> None:
    with pytest.raises(JiraError, match="not a Jira project key"):
        Jira(httpx.Client(), 'DEMO" OR project != "')
