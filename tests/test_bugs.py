import httpx
import pytest

from tmsync.bugs import report_failures
from tmsync.fingerprint import label, normalise
from tmsync.jira import Jira, JiraError
from tmsync.kiwi import case_summary, connect
from tmsync.report import Outcome, TestResult

REQUIREMENTS = {"DEMO-1": "a requirement"}
FAILURE = TestResult("c::t", Outcome.FAILED, ("DEMO-1", "DEMO-404"), "assert 1 == 2", "trace")


class FakeJira:
    """A Jira that remembers, so that a second publish sees the first one."""

    def __init__(self) -> None:
        self.bugs: dict[str, str] = {}  # label -> key
        self.lines: dict[str, list[str]] = {}
        self.links: list[tuple[str, str]] = []
        self.attached: list[str] = []
        self.writes = 0

    def open_bug(self, label: str) -> str | None:
        return self.bugs.get(label)

    def mentions(self, key: str, line: str) -> bool:
        return line in self.lines[key]

    def create_bug(self, summary: str, labels: list[str], lines: list[str]) -> str:
        key = f"DEMO-{len(self.bugs) + 2}"
        self.bugs[labels[1]] = key
        self.lines[key] = lines
        self.writes += 1
        return key

    def attach(self, key: str, filename: str, content: str) -> None:
        self.attached.append(content)

    def relate(self, bug: str, requirement: str) -> None:
        self.links.append((bug, requirement))

    def comment(self, key: str, lines: list[str]) -> None:
        self.lines[key] += lines
        self.writes += 1


def publish(jira: FakeJira, build: str, *, dry_run: bool = False) -> list[str]:
    passed = TestResult("c::ok", Outcome.PASSED, ())
    flaky = TestResult("c::shaky", Outcome.FLAKY, ())
    actions = report_failures(
        jira,  # type: ignore[arg-type]
        [FAILURE, passed, flaky],
        REQUIREMENTS,
        build,
        dry_run=dry_run,
    )
    return [action.action for action in actions]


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
    assert jira.attached == ["trace"]


def test_build_10_is_not_mistaken_for_build_1() -> None:
    jira = FakeJira()
    publish(jira, "10")
    assert publish(jira, "1") == ["commented"]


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
