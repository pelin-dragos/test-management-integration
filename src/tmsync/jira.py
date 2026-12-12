"""The few Jira Cloud REST calls the publisher needs."""

import re
from collections.abc import Iterator
from typing import Any

import httpx

_PROJECT_KEY = re.compile(r"[A-Z][A-Z0-9_]+")


class JiraError(Exception):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def _paragraph(text: str) -> dict[str, Any]:
    return {"type": "paragraph", "content": [{"type": "text", "text": text}]}


def _document(*lines: str) -> dict[str, Any]:
    """Atlassian Document Format, one paragraph per line."""
    return {"type": "doc", "version": 1, "content": [_paragraph(line) for line in lines if line]}


def _lines(node: Any) -> Iterator[str]:
    """The text of each text node in a document."""
    if isinstance(node, dict):
        if node.get("type") == "text":
            yield node.get("text", "")
        for child in node.get("content", []):
            yield from _lines(child)


class Jira:
    def __init__(self, client: httpx.Client, project: str) -> None:
        if not _PROJECT_KEY.fullmatch(project):
            raise JiraError(f"{project!r} is not a Jira project key")
        self._client = client
        self._project = project

    def _call(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = self._client.request(method, path, **kwargs)
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            raise JiraError(f"Jira answered {status} to {method} {path}", status) from error
        except httpx.HTTPError as error:
            raise JiraError(f"Cannot reach Jira: {error}") from error
        return response.json() if response.content else None

    def check_sign_in(self) -> None:
        """Jira treats bad credentials as anonymous and answers searches with an empty list,
        which would read as "no such bug yet". Only /myself says so openly."""
        try:
            self._call("GET", "/rest/api/3/myself")
        except JiraError as error:
            if error.status != 401:
                raise
            raise JiraError(
                f"{error}. Check that JIRA_EMAIL is the account that made the token and that "
                "the token was created without scopes."
            ) from error

    def _search(self, condition: str, fields: list[str]) -> Iterator[dict[str, Any]]:
        body: dict[str, Any] = {
            "jql": f'project = "{self._project}" AND {condition}',
            "fields": fields,
            "maxResults": 100,
        }
        while True:
            page = self._call("POST", "/rest/api/3/search/jql", json=body)
            yield from page["issues"]
            if not page.get("nextPageToken"):
                return
            body["nextPageToken"] = page["nextPageToken"]

    def requirements(self) -> dict[str, str]:
        """Story key -> summary."""
        found = self._search("issuetype = Story ORDER BY key", ["summary"])
        return {issue["key"]: issue["fields"]["summary"] for issue in found}

    def open_bug(self, label: str) -> str | None:
        """The oldest bug with this label that is not done."""
        found = self._search(
            f'labels = "{label}" AND statusCategory != Done ORDER BY created ASC', ["summary"]
        )
        return next((issue["key"] for issue in found), None)

    def create_story(self, summary: str) -> str:
        return self._create("Story", summary, [], [])

    def create_bug(self, summary: str, labels: list[str], lines: list[str]) -> str:
        return self._create("Bug", summary, labels, lines)

    def _create(self, kind: str, summary: str, labels: list[str], lines: list[str]) -> str:
        fields: dict[str, Any] = {
            "project": {"key": self._project},
            "issuetype": {"name": kind},
            "summary": " ".join(summary.split())[:255],
            "labels": labels,
        }
        if lines:
            fields["description"] = _document(*lines)
        return str(self._call("POST", "/rest/api/3/issue", json={"fields": fields})["key"])

    def mentions(self, key: str, line: str) -> bool:
        """Whether the description or a recent comment has exactly this line."""
        issue = self._call("GET", f"/rest/api/3/issue/{key}", params={"fields": "description"})
        documents = [issue["fields"].get("description")]
        comments = self._call(
            "GET",
            f"/rest/api/3/issue/{key}/comment",
            params={"orderBy": "-created", "maxResults": 100},
        )
        documents += [comment["body"] for comment in comments["comments"]]
        return any(line in _lines(document) for document in documents)

    def comment(self, key: str, lines: list[str]) -> None:
        self._call("POST", f"/rest/api/3/issue/{key}/comment", json={"body": _document(*lines)})

    def attach(self, key: str, filename: str, content: str) -> None:
        self._call(
            "POST",
            f"/rest/api/3/issue/{key}/attachments",
            headers={"X-Atlassian-Token": "no-check"},
            files={"file": (filename, content.encode(), "text/plain")},
        )

    def relate(self, bug: str, requirement: str) -> None:
        body = {
            "type": {"name": "Relates"},
            "inwardIssue": {"key": bug},
            "outwardIssue": {"key": requirement},
        }
        self._call("POST", "/rest/api/3/issueLink", json=body)
