from pathlib import Path

RECORDED = Path(__file__).resolve().parent / "data" / "jira"


def test_recorded_answers_hold_nothing_personal() -> None:
    for path in RECORDED.glob("*.json"):
        text = path.read_text(encoding="utf-8").lower()
        for forbidden in ("atlassian", "@", "accountid", "displayname", "emailaddress", "http"):
            assert forbidden not in text, f"{path.name} holds {forbidden!r}"
