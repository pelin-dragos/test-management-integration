"""Redaction, retries and the guards of the command line."""

from pathlib import Path

import httpx
import pytest

from tmsync.cli import main
from tmsync.jira import Jira, JiraError
from tmsync.redact import redact, redact_result
from tmsync.report import Outcome, TestResult


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("Authorization: Bearer abc.def-123456", "abc.def-123456"),
        ("Basic dXNlcjpwYXNzd29yZA==", "dXNlcjpwYXNzd29yZA"),
        ("token=s3cr3t-value", "s3cr3t-value"),
        ('{"api_key": "k-12345"}', "k-12345"),
        ("ATATT3xFfGF0abcdefghij", "ATATT3xFfGF0"),
        ("key AKIAABCDEFGHIJKLMNOP", "AKIAABCDEFGHIJKLMNOP"),
        ("eyJhbGciOiJ9.eyJzdWIiOiIxIn0.c2ln", "eyJzdWIiOiIxIn0"),
        ("postgres://ana:pa55word@db/x", "pa55word"),
        ("mail ana.pop@example.test now", "ana.pop@example.test"),
        (r"C:\Users\Ana\project\x.py", "Ana"),
        ("/home/ana/project/x.py", "ana"),
        ("-----BEGIN RSA PRIVATE KEY-----\nMIIE\n-----END RSA PRIVATE KEY-----", "MIIE"),
    ],
    ids=[
        "bearer",
        "basic",
        "assignment",
        "json",
        "atlassian",
        "aws",
        "jwt",
        "url",
        "email",
        "windows-home",
        "unix-home",
        "private-key",
    ],
)
def test_redacts(text: str, secret: str) -> None:
    assert secret not in redact(text)
    assert redact(redact(text)) == redact(text)


def test_leaves_an_ordinary_failure_alone() -> None:
    text = "assert 10 == 15\n  +  where 10 = total([5, 7, 3])\nshop/tests/test_cart.py:9"
    assert redact(text, ["", "short"]) == text


def test_removes_a_known_secret_and_cleans_the_test_id() -> None:
    result = TestResult("c::t[ana@example.test]", Outcome.FAILED, (), "got zzzz-known-zzzz")
    cleaned = redact_result(result, ["zzzz-known-zzzz"])
    assert cleaned.test_id == "c::t[<email>]"
    assert cleaned.message == "got <redacted>"


def jira(*answers: httpx.Response) -> tuple[Jira, list[float], list[httpx.Request]]:
    waits: list[float] = []
    seen: list[httpx.Request] = []
    queue = list(answers)

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return queue.pop(0) if len(queue) > 1 else queue[0]

    client = httpx.Client(base_url="https://jira.test", transport=httpx.MockTransport(handle))
    return Jira(client, "DEMO", sleep=waits.append), waits, seen


def limited(after: str = "3") -> httpx.Response:
    return httpx.Response(429, headers={"Retry-After": after})


def test_waits_as_long_as_jira_asks() -> None:
    client, waits, seen = jira(limited(), httpx.Response(201, json={"key": "DEMO-2"}))
    assert client.create_story("s") == "DEMO-2"
    assert (waits, len(seen)) == ([3.0], 2)


def test_gives_up_after_four_attempts() -> None:
    client, waits, seen = jira(httpx.Response(429))
    with pytest.raises(JiraError, match="429"):
        client.create_story("s")
    assert (waits, len(seen)) == ([1.0, 2.0, 4.0], 4)


def test_does_not_wait_an_hour() -> None:
    client, waits, seen = jira(limited("3600"))
    with pytest.raises(JiraError):
        client.check_sign_in()
    assert (waits, len(seen)) == ([], 1)


def test_repeats_a_read_but_not_a_write_after_a_gateway_error() -> None:
    client, _, seen = jira(httpx.Response(503), httpx.Response(200, json={}))
    client.check_sign_in()
    assert len(seen) == 2
    client, _, seen = jira(httpx.Response(503))
    with pytest.raises(JiraError):
        client.create_story("s")
    assert len(seen) == 1  # it may have been created: a second POST could make two


@pytest.mark.parametrize(
    ("event", "flags", "message"),
    [
        ("pull_request", ["--open-bugs"], "not allowed on a pull request"),
        ("pull_request_target", ["--open-bugs"], "not allowed on a pull request"),
        ("push", ["--max-new-bugs", "0"], "at least 1"),
    ],
)
def test_the_command_refuses(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    event: str,
    flags: list[str],
    message: str,
) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", event)
    arguments = ["publish", "r.xml", "--product", "p", "--version", "1", "--build", "1"]
    assert main(arguments + flags) == 2
    assert message in capsys.readouterr().err


def test_an_error_message_is_redacted_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "password=hunter2secret.xml"
    assert main(["trace", str(path), "--requirements", "r.toml"]) == 2
    assert "hunter2secret" not in capsys.readouterr().err
