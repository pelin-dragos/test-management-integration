import httpx
import pytest
from spike_jira import run


def client_for(issues: list[str], types: tuple[str, ...] = ("Task", "Bug")) -> httpx.Client:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/myself"):
            return httpx.Response(200, json={})
        if request.url.path.endswith("/search/jql"):
            return httpx.Response(200, json={"issues": [{"key": key} for key in issues]})
        if request.url.path.endswith("/issuetypes"):
            listed = [{"id": str(i), "name": name} for i, name in enumerate(types)]
            return httpx.Response(200, json={"issueTypes": listed})
        issues.append("DEMO-1")
        return httpx.Response(201, json={"key": "DEMO-1"})

    return httpx.Client(base_url="https://jira.test", transport=httpx.MockTransport(handle))


def test_creates_the_bug_once() -> None:
    issues: list[str] = []
    client = client_for(issues)
    assert run(client, "DEMO", pause=0).startswith("Created DEMO-1")
    assert run(client, "DEMO", pause=0).startswith("Already there")
    assert issues == ["DEMO-1"]


def test_stops_when_the_project_has_no_bug_type() -> None:
    issues: list[str] = []
    with pytest.raises(SystemExit, match='no "Bug" issue type'):
        run(client_for(issues, types=("Task",)), "DEMO", pause=0)
    assert issues == []


def test_stops_when_the_sign_in_is_refused() -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(401))
    client = httpx.Client(base_url="https://jira.test", transport=transport)
    with pytest.raises(SystemExit, match="refused the sign-in"):
        run(client, "DEMO", pause=0)
