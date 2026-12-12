"""Record one publishing round against the real Jira, for the virtual Jira of the tests.

Run once: uv run --env-file .env python scripts/record_jira.py
It creates one story-less bug in the project. Only the fields named in KEPT are saved, so names,
emails, ids, avatars and the site address never reach the repository.
"""

import json
import os
from pathlib import Path
from typing import Any

import httpx

from tmsync.bugs import report_failures
from tmsync.jira import Jira
from tmsync.report import Outcome, TestResult

TARGET = Path(__file__).resolve().parent.parent / "tests" / "data" / "jira"

KEPT = {
    "key", "fields", "summary", "issues", "isLast", "comments", "body", "description",
    "type", "version", "content", "text", "startAt", "maxResults", "total",
    "labels", "attachment", "filename", "issuelinks", "inwardIssue", "outwardIssue",
}  # fmt: skip


def clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: clean(item)
            for key, item in value.items()
            # "content" holds the nodes of a document, but in an attachment it is a URL.
            if key in KEPT and not (key == "content" and isinstance(item, str))
        }
    if isinstance(value, list):
        return [clean(item) for item in value]
    return value


def main() -> None:
    recorded: dict[str, Any] = {}

    def keep(response: httpx.Response) -> None:
        response.read()
        path = response.request.url.path
        name = (
            "myself" if path.endswith("/myself")
            else "search_stories" if path.endswith("/search/jql")
            and b"Story" in response.request.content
            else "search_bug" if path.endswith("/search/jql")
            else "comments" if path.endswith("/comment") and response.request.method == "GET"
            else "add_comment" if path.endswith("/comment")
            else "attach" if path.endswith("/attachments")
            else "link" if path.endswith("/issueLink")
            else "create_issue" if response.request.method == "POST"
            else "remove_label" if response.request.method == "PUT"
            else "parts" if "attachment" in str(response.request.url.query)
            else "issue"
        )  # fmt: skip
        body = clean(response.json()) if response.content else None
        # The first answer of each kind, except a search that found something.
        if name not in recorded or (name == "search_bug" and body and body["issues"]):
            recorded[name] = {"status": response.status_code, "body": body}

    failure = TestResult(
        "recording::test_sample_failure", Outcome.FAILED, ("TMS-2",), "recorded failure", "trace"
    )
    auth = (os.environ["JIRA_EMAIL"], os.environ["JIRA_TOKEN"])
    with httpx.Client(
        base_url=os.environ["JIRA_URL"], auth=auth, timeout=30, event_hooks={"response": [keep]}
    ) as client:
        jira = Jira(client, os.environ["JIRA_PROJECT_KEY"])
        jira.check_sign_in()
        requirements = jira.requirements()
        for build in ("record-1", "record-2"):
            for action in report_failures(jira, [failure], requirements, build, open_bugs=True):
                print(f"{action.action}: {action.key}")
        jira.parts(action.key)

    TARGET.mkdir(parents=True, exist_ok=True)
    for name, answer in recorded.items():
        text = json.dumps(answer, indent=2) + "\n"
        (TARGET / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")
    print(f"Saved: {', '.join(sorted(recorded))}")


if __name__ == "__main__":
    main()
