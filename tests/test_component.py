"""`tmsync publish` against the real local Kiwi TCMS and a virtual Jira.

The virtual Jira answers with what the real one answered once (tests/data/jira, recorded by
scripts/record_jira.py).
"""

import json
import subprocess
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from kiwi_local import ADMIN_PASSWORD, ADMIN_USER, CA_FILE, URL
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy

from tmsync.cli import main
from tmsync.kiwi import connect, publish
from tmsync.report import Outcome, TestResult

pytestmark = pytest.mark.docker

ROOT = Path(__file__).resolve().parent.parent
RECORDED = ROOT / "tests" / "data" / "jira"
WIREMOCK = (
    "wiremock/wiremock:3.13.2-3"
    "@sha256:0d4ecb3e4dc8213fd7a4d37d6a78f6e6b553a6d2e15bd51b0999781282ac61b3"
)
API = "/rest/api/3"


def stubs() -> list[dict[str, Any]]:
    def answer(name: str) -> dict[str, Any]:
        saved = json.loads((RECORDED / f"{name}.json").read_text(encoding="utf-8"))
        return {"status": saved["status"]} | (
            {} if saved["body"] is None else {"jsonBody": saved["body"]}
        )

    def stub(method: str, url: str, response: dict[str, Any], **more: Any) -> dict[str, Any]:
        request = {"method": method, "urlPath": url} | more.pop("request", {})
        return {"request": request, "response": response, **more}

    search = f"{API}/search/jql"
    by_label = {"bodyPatterns": [{"contains": "labels"}]}
    nothing = {"status": 200, "jsonBody": {"issues": [], "isLast": True}}
    key = json.loads((RECORDED / "create_issue.json").read_text(encoding="utf-8"))["body"]["key"]
    bug = {"scenarioName": "bug"}
    return [
        stub("GET", f"{API}/myself", answer("myself")),
        stub("POST", search, answer("search_stories"),
             request={"bodyPatterns": [{"contains": "Story"}]}),
        # No bug until one is created, then search finds it.
        stub("POST", search, nothing, request=by_label, requiredScenarioState="Started", **bug),
        stub("POST", search, answer("search_bug"), request=by_label,
             requiredScenarioState="filed", **bug),
        stub("POST", f"{API}/issue", answer("create_issue"), newScenarioState="filed", **bug),
        stub("GET", f"{API}/issue/{key}", answer("issue"),
             request={"queryParameters": {"fields": {"equalTo": "description"}}}),
        stub("PUT", f"{API}/issue/{key}", answer("remove_label")),
        stub("GET", f"{API}/issue/{key}/comment", answer("comments")),
        stub("POST", f"{API}/issue/{key}/comment", answer("add_comment")),
        stub("POST", f"{API}/issue/{key}/attachments", answer("attach")),
        stub("POST", f"{API}/issueLink", answer("link")),
    ]  # fmt: skip


@pytest.fixture(scope="module")
def kiwi() -> Any:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "kiwi_setup.py")], check=True)
    return connect(URL, ADMIN_USER, ADMIN_PASSWORD, str(CA_FILE))


@pytest.fixture
def virtual_jira(monkeypatch: pytest.MonkeyPatch) -> Iterator[httpx.Client]:
    ready = HttpWaitStrategy(8080, "/__admin/health").for_status_code(200)
    with DockerContainer(WIREMOCK).with_exposed_ports(8080).waiting_for(ready) as container:
        url = f"http://127.0.0.1:{container.get_exposed_port(8080)}"
        with httpx.Client(base_url=url) as client:
            for mapping in stubs():
                client.post("/__admin/mappings", json=mapping).raise_for_status()
            settings = {
                "JIRA_URL": url,
                "JIRA_EMAIL": "test@example.test",
                "JIRA_TOKEN": "not-a-real-token",
                "JIRA_PROJECT_KEY": "TMS",
                "KIWI_URL": URL,
                "KIWI_USER": ADMIN_USER,
                "KIWI_PASSWORD": ADMIN_PASSWORD,
                "KIWI_CA_FILE": str(CA_FILE),
            }
            # In CI this is "pull_request", which would refuse --open-bugs against the virtual Jira.
            monkeypatch.delenv("GITHUB_EVENT_NAME", raising=False)
            for name, value in settings.items():
                monkeypatch.setenv(name, value)
            yield client


def sent(jira: httpx.Client, method: str, path: str) -> int:
    pattern = {"method": method, "urlPathPattern": path}
    return int(jira.post("/__admin/requests/count", json=pattern).json()["count"])


def report(path: Path, *, failing: bool = True) -> Path:
    failure = '<failure message="assert 1 == 2">trace</failure>' if failing else ""
    path.write_text(
        '<testsuite><testcase classname="recording" name="test_sample_failure">'
        f'<properties><property name="requirement" value="TMS-2"/></properties>{failure}'
        "</testcase></testsuite>",
        encoding="utf-8",
    )
    return path


def in_kiwi(rpc: Any, product: str) -> dict[str, int]:
    product_id = rpc.Product.filter({"name": product})[0]["id"]
    executions = rpc.TestExecution.filter({"run__plan__product": product_id})
    return {
        "cases": len(rpc.TestCase.filter({"category__product": product_id})),
        "runs": len(rpc.TestRun.filter({"plan__product": product_id})),
        "executions": len(executions),
        "comments": sum(len(rpc.TestExecution.get_comments(e["id"])) for e in executions),
    }


def test_publishing_twice_changes_nothing(
    kiwi: Any, virtual_jira: httpx.Client, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    product = f"component-{uuid.uuid4().hex[:8]}"
    failing = report(tmp_path / "failing.xml")

    def publish(build: str, path: Path = failing, *flags: str) -> str:
        code = main(["publish", str(path), "--product", product, "--version", "1",
                     "--build", build, "--open-bugs", *flags])  # fmt: skip
        output = capsys.readouterr()
        assert code == 0, output.err
        return output.out

    assert "Jira created: TMS-9" in publish("record-1")
    once = in_kiwi(kiwi, product)
    assert once == {"cases": 1, "runs": 1, "executions": 1, "comments": 1}

    assert "Jira unchanged: TMS-9" in publish("record-1")
    assert in_kiwi(kiwi, product) == once
    assert sent(virtual_jira, "POST", f"{API}/issue") == 1
    assert sent(virtual_jira, "POST", f"{API}/issue/TMS-9/attachments") == 1
    assert sent(virtual_jira, "POST", f"{API}/issueLink") == 1
    assert sent(virtual_jira, "POST", f"{API}/issue/TMS-9/comment") == 0

    assert "Jira commented: TMS-9" in publish("record-2")
    assert in_kiwi(kiwi, product) == {"cases": 1, "runs": 2, "executions": 2, "comments": 2}

    # A CI job run again for the same build, now passing: the result is corrected, not added.
    publish("record-2", report(tmp_path / "fixed.xml", failing=False))
    assert in_kiwi(kiwi, product) == {"cases": 1, "runs": 2, "executions": 2, "comments": 2}


def test_a_secret_in_a_failure_reaches_neither_tool(
    kiwi: Any, virtual_jira: httpx.Client, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    product = f"component-{uuid.uuid4().hex[:8]}"
    path = tmp_path / "leaky.xml"
    path.write_text(
        '<testsuite><testcase classname="recording" name="test_sample_failure">'
        '<failure message="login failed, password=hunter2secret">'
        "Authorization: Bearer abcdef0123456789 sent by ana@example.test</failure>"
        "</testcase></testsuite>",
        encoding="utf-8",
    )
    code = main(["publish", str(path), "--product", product, "--version", "1", "--build", "1",
                 "--open-bugs"])  # fmt: skip
    assert code == 0
    requests = virtual_jira.get("/__admin/requests").text
    product_id = kiwi.Product.filter({"name": product})[0]["id"]
    execution = kiwi.TestExecution.filter({"run__plan__product": product_id})[0]
    everything = requests + str(kiwi.TestExecution.get_comments(execution["id"]))
    everything += capsys.readouterr().out
    assert "password=<redacted>" in everything
    for secret in ("hunter2secret", "abcdef0123456789", "ana@example.test"):
        assert secret not in everything


def test_a_refused_sign_in_stops_before_anything_is_written(
    kiwi: Any, virtual_jira: httpx.Client, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    refused = {"request": {"method": "GET", "urlPath": f"{API}/myself"},
               "response": {"status": 401}, "priority": 1}  # fmt: skip
    virtual_jira.post("/__admin/mappings", json=refused).raise_for_status()
    product = f"component-{uuid.uuid4().hex[:8]}"
    code = main(["publish", str(report(tmp_path / "r.xml")), "--product", product,
                 "--version", "1", "--build", "1", "--open-bugs"])  # fmt: skip
    assert code == 2
    assert "refused" not in capsys.readouterr().out
    assert sent(virtual_jira, "POST", ".*") == 0
    assert kiwi.Product.filter({"name": product}) == []


class StopsAtTheComment:
    """The real Kiwi, except that adding a comment fails: a run cut off half way."""

    def __init__(self, rpc: Any) -> None:
        self._rpc = rpc

    def __getattr__(self, name: str) -> Any:
        real = getattr(self._rpc, name)
        if name != "TestExecution":
            return real

        class Execution:
            filter, update, get_comments = real.filter, real.update, real.get_comments

            def add_comment(self, *args: Any) -> None:
                raise ConnectionError("cut off")

        return Execution()


def test_a_comment_lost_half_way_is_added_by_the_next_run(kiwi: Any) -> None:
    product = f"component-{uuid.uuid4().hex[:8]}"
    results = [TestResult("c::t", Outcome.FAILED, (), "assert 1 == 2")]
    with pytest.raises(ConnectionError):
        publish(StopsAtTheComment(kiwi), results, product, "1", "1")
    publish(kiwi, results, product, "1", "1")
    publish(kiwi, results, product, "1", "1")
    assert in_kiwi(kiwi, product) == {"cases": 1, "runs": 1, "executions": 1, "comments": 1}
