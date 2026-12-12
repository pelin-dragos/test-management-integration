"""Create the sample's requirements as stories in Jira, once, and write their keys back.

Run: uv run --env-file .env python scripts/seed_jira.py
"""

import os
import re
from pathlib import Path

import httpx

from tmsync.jira import Jira
from tmsync.trace import read_requirements

SAMPLE = Path(__file__).resolve().parent.parent / "sample"


def main() -> None:
    wanted = read_requirements(SAMPLE / "requirements.toml")
    auth = (os.environ["JIRA_EMAIL"], os.environ["JIRA_TOKEN"])
    with httpx.Client(base_url=os.environ["JIRA_URL"], auth=auth, timeout=30) as client:
        jira = Jira(client, os.environ["JIRA_PROJECT_KEY"])
        jira.check_sign_in()
        existing = {title: key for key, title in jira.requirements().items()}
        keys = {}
        for old, title in wanted.items():
            keys[old] = existing.get(title) or jira.create_story(title)
            print(f"{keys[old]}: {title}")

    # Jira chooses the keys; make the sample name the same ones.
    changed = {old: new for old, new in keys.items() if old != new}
    if changed:
        for path in [SAMPLE / "requirements.toml", SAMPLE / "tests" / "test_shop.py"]:
            text = path.read_text(encoding="utf-8")
            pattern = "|".join(rf"\b{re.escape(old)}\b" for old in changed)
            path.write_text(re.sub(pattern, lambda m: changed[m[0]], text), encoding="utf-8")
        print(f"Sample keys updated: {changed}")


if __name__ == "__main__":
    main()
