"""Removes secrets and personal data from text before it leaves this machine."""

import dataclasses
import re
from collections.abc import Iterable

from tmsync.report import TestResult

HIDDEN = "<redacted>"

# Order matters: whole blocks and headers before the looser name=value rule.
_PATTERNS = (
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",
                re.DOTALL), HIDDEN),
    (re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9+/_.=-]{8,}"), rf"\1 {HIDDEN}"),
    (re.compile(r"\beyJ[\w-]+\.[\w-]+\.[\w-]+"), HIDDEN),  # JSON web token
    (re.compile(r"\b(?:ATATT|ghp_|gho_|ghs_|github_pat_|sk-|xox[bap]-)[\w=-]{10,}"), HIDDEN),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), HIDDEN),
    (re.compile(r"(?<=://)[^/\s:@]+:[^/\s@]+(?=@)"), HIDDEN),  # credentials in a URL
    (re.compile(r"""(?i)((?:password|passwd|secret|token|api[_-]?key)["']?\s*[:=]\s*["']?)"""
                r"""(?!<redacted>)[^\s"',;&)]{4,}"""), rf"\1{HIDDEN}"),
    (re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"), "<email>"),
    (re.compile(r"""(?i)((?:[a-z]:\\+users\\+|/home/|/users/))[^\\/\s:"']+"""), r"\1<user>"),
)  # fmt: skip


def redact(text: str, secrets: Iterable[str] = ()) -> str:
    """`secrets` are values known to be secret; they are removed wherever they appear."""
    for secret in secrets:
        if len(secret) >= 8:  # a shorter value would blank out ordinary words
            text = text.replace(secret, HIDDEN)
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def redact_result(result: TestResult, secrets: Iterable[str] = ()) -> TestResult:
    """Every text of a result, including the test id: parameters often end up in it."""
    known = tuple(secrets)
    return dataclasses.replace(
        result,
        test_id=redact(result.test_id, known),
        message=redact(result.message, known),
        details=redact(result.details, known),
    )
