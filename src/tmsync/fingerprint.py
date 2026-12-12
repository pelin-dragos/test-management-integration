"""Recognises the same failure when it is seen again."""

import hashlib
import re

LABEL_PREFIX = "tmsync-"

# What changes between two sightings of one failure, replaced before hashing.
_VOLATILE = (
    (re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"), "<id>"),
    (re.compile(r"0x[0-9a-f]+"), "<address>"),
    (re.compile(r"(?:[a-z]:)?(?:[\\/][\w.\-]+){2,}"), "<path>"),
    (re.compile(r"\d+"), "<n>"),
)


def normalise(message: str) -> str:
    """The first line of an error message without ids, addresses, paths and numbers."""
    line = next(iter(message.strip().splitlines()), "").lower()
    for pattern, placeholder in _VOLATILE:
        line = pattern.sub(placeholder, line)
    return " ".join(line.split())


def label(test_id: str, message: str) -> str:
    """The Jira label that marks the bug of this failure."""
    digest = hashlib.sha256(f"{test_id}\n{normalise(message)}".encode()).hexdigest()
    return LABEL_PREFIX + digest[:16]
