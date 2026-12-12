"""Stage 1 spike: create one bug in Jira, once, and measure how long search takes to see it.

Run: uv run --env-file .env python scripts/spike_jira.py
"""

import os
import sys
import time

import httpx

LABEL = "tmsync-spike"


def find(client: httpx.Client, project: str) -> list[str]:
    body = {"jql": f'project = "{project}" AND labels = {LABEL}', "fields": ["summary"]}
    response = client.post("/rest/api/3/search/jql", json=body)
    response.raise_for_status()
    return [issue["key"] for issue in response.json()["issues"]]


def bug_type_id(client: httpx.Client, project: str) -> str:
    response = client.get(f"/rest/api/3/issue/createmeta/{project}/issuetypes")
    response.raise_for_status()
    types = {item["name"]: str(item["id"]) for item in response.json()["issueTypes"]}
    if "Bug" not in types:
        raise SystemExit(f'Project {project} has no "Bug" issue type. It has: {", ".join(types)}')
    return types["Bug"]


def create(client: httpx.Client, project: str) -> str:
    text = {"type": "text", "text": "Created by the stage 1 spike. Safe to delete."}
    fields = {
        "project": {"key": project},
        "issuetype": {"id": bug_type_id(client, project)},
        "summary": "tmsync spike",
        "labels": [LABEL],
        "description": {
            "type": "doc",
            "version": 1,
            "content": [{"type": "paragraph", "content": [text]}],
        },
    }
    response = client.post("/rest/api/3/issue", json={"fields": fields})
    response.raise_for_status()
    return str(response.json()["key"])


def check_sign_in(client: httpx.Client) -> None:
    """Jira treats bad credentials as anonymous and answers searches with an empty list,
    which would read as "no such bug yet". Only /myself says so openly."""
    response = client.get("/rest/api/3/myself")
    if response.status_code == 401:
        raise SystemExit(
            "Jira refused the sign-in. Check that JIRA_EMAIL is the account that made the token "
            "and that the token was created without scopes."
        )
    response.raise_for_status()


def run(client: httpx.Client, project: str, pause: float = 1.0, attempts: int = 60) -> str:
    check_sign_in(client)
    existing = find(client, project)
    if existing:
        return f"Already there, nothing created: {', '.join(existing)}"
    key = create(client, project)
    started = time.monotonic()
    for _ in range(attempts):
        if key in find(client, project):
            return f"Created {key}; search saw it after {time.monotonic() - started:.1f} s"
        time.sleep(pause)
    return f"Created {key}; search still did not see it after {time.monotonic() - started:.0f} s"


def main() -> None:
    names = ("JIRA_URL", "JIRA_EMAIL", "JIRA_TOKEN", "JIRA_PROJECT_KEY")
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        sys.exit(f"Fill in .env first. Missing: {', '.join(missing)}")
    url, email, token, project = (os.environ[name] for name in names)
    if not url.startswith("https://"):
        sys.exit("JIRA_URL must start with https://")
    with httpx.Client(base_url=url, auth=(email, token), timeout=30) as client:
        try:
            print(run(client, project))
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            sys.exit(f"Jira answered {status} to {error.request.url.path}")


if __name__ == "__main__":
    main()
