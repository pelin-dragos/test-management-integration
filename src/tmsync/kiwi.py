"""Records results in Kiwi TCMS so that publishing the same build twice changes nothing.

The official JUnit plugin opens a new run on every send (docs/stage-1-spike.md), hence this.
"""

import hashlib
import ssl
from dataclasses import dataclass
from typing import Any

from tcms_api.xmlrpc import SafeCookieTransport, TCMSXmlrpc

from tmsync.report import Outcome, TestResult

STATUS_NAMES = {
    Outcome.PASSED: "PASSED",
    Outcome.FLAKY: "PASSED",
    Outcome.FAILED: "FAILED",
    Outcome.ERROR: "ERROR",
    Outcome.SKIPPED: "WAIVED",
}
_SUMMARY_LENGTH = 255


@dataclass(frozen=True)
class KiwiRecord:
    run_id: int
    written: int  # executions whose status changed
    unchanged: int


def connect(url: str, username: str, password: str, ca_file: str | None = None) -> Any:
    """Sign in to Kiwi TCMS and return its XML-RPC object.

    `ca_file` is trusted for this connection only. `SSL_CERT_FILE` would instead replace the
    trusted authorities of the whole process and break the connection to Jira.
    """
    if not url.startswith("https://"):
        raise ValueError("KIWI_URL must start with https://")
    context = ssl.create_default_context(cafile=ca_file)

    class Connection(TCMSXmlrpc):  # type: ignore[misc]  # the library has no types
        transport = SafeCookieTransport(context=context)

    return Connection(username, password, url).server


def case_summary(test_id: str) -> str:
    """A test case is found by its summary, which Kiwi limits in length."""
    if len(test_id) <= _SUMMARY_LENGTH:
        return test_id
    digest = hashlib.sha256(test_id.encode()).hexdigest()[:12]
    return f"{test_id[: _SUMMARY_LENGTH - 13]}~{digest}"


def _get_or_create(model: Any, query: dict[str, Any], extra: dict[str, Any] | None = None) -> Any:
    found = model.filter(query)
    return found[0] if found else model.create(query | (extra or {}))


def publish(
    rpc: Any, results: list[TestResult], product: str, version: str, build: str
) -> KiwiRecord:
    """`rpc` is what `connect` returns."""
    classification = rpc.Classification.filter({})[0]["id"]
    found = rpc.Product.filter({"name": product})
    product_id = (
        found[0]["id"]
        if found
        else rpc.Product.create({"name": product, "classification": classification})["id"]
    )
    version_id = _get_or_create(rpc.Version, {"product": product_id, "value": version})["id"]
    build_id = _get_or_create(rpc.Build, {"version": version_id, "name": build})["id"]
    plan_type = _get_or_create(rpc.PlanType, {"name": "Integration"})["id"]
    plan = _get_or_create(
        rpc.TestPlan,
        {
            "name": f"tmsync: {product} {version}",
            "product": product_id,
            "product_version": version_id,
        },
        {"type": plan_type, "text": "Created by tmsync", "is_active": True},
    )
    plan_id = plan["id"]
    runs = rpc.TestRun.filter({"plan": plan_id, "build": build_id})
    if runs:
        run_id = runs[0]["id"]
    else:
        author = rpc.TestPlan.filter({"pk": plan_id})[0]["author"]
        run_id = rpc.TestRun.create(
            {
                "summary": f"tmsync: {product} {version}, build {build}",
                "plan": plan_id,
                "build": build_id,
                "manager": author,
                "default_tester": author,
            }
        )["id"]

    category = rpc.Category.filter({"product": product_id})[0]["id"]
    priority = rpc.Priority.filter({})[0]["id"]
    confirmed = rpc.TestCaseStatus.filter({"name": "CONFIRMED"})[0]["id"]
    statuses = {
        name: rpc.TestExecutionStatus.filter({"name": name})[0]["id"]
        for name in set(STATUS_NAMES.values())
    }

    written = unchanged = 0
    for result in results:
        case_id = _get_or_create(
            rpc.TestCase,
            {"summary": case_summary(result.test_id), "category__product": product_id},
            {
                "category": category,
                "priority": priority,
                "case_status": confirmed,
                "is_automated": True,
            },
        )["id"]
        if not rpc.TestCase.filter({"pk": case_id, "plan": plan_id}):
            rpc.TestPlan.add_case(plan_id, case_id)
        executions = rpc.TestExecution.filter({"run": run_id, "case": case_id})
        if not executions:
            added = rpc.TestRun.add_case(run_id, case_id)
            executions = added if isinstance(added, list) else [added]
        execution = executions[0]
        status = statuses[STATUS_NAMES[result.outcome]]
        if execution["status"] == status:
            unchanged += 1
        else:
            rpc.TestExecution.update(execution["id"], {"status": status})
            written += 1
        note = " ".join(result.message.split())[:500]
        if result.outcome is Outcome.FLAKY:
            note = "Flaky: passed only when it was run again."
        # Looked up rather than tied to the status change, so that a run which stopped between
        # the two is completed by the next one.
        if note:
            existing = rpc.TestExecution.get_comments(execution["id"])
            if not any(item["comment"] == note for item in existing):
                rpc.TestExecution.add_comment(execution["id"], note)
    return KiwiRecord(run_id, written, unchanged)
