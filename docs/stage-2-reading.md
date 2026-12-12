# Stage 2: reading results and mapping

2026-12-12. Code in `src/tmsync/`, sample in `sample/`.

## What a result can be

| Result | When |
|---|---|
| passed, failed, error, skipped | what the report says |
| flaky | the test is listed more than once in one suite and the last entry passed |

The same test in **different** suites (for example one per browser) keeps the worst result.

A requirement is `failed` if any of its tests failed, else `flaky`, `not run` (all skipped),
`partly run` (some skipped), `passed`, or `no test`.

## Found on the way

**pytest-rerunfailures 16.7 writes a failed attempt that is being retried as a passing test
case**, with no failure element. A consistently failing test appears as "passing, then failed", and
a flaky one as two passes. A reader that trusted each entry would report flaky tests as passed.
`tests/data/pytest_rerun.xml` is a real report that shows it.

A report with no tests is refused: it usually means the tests never ran.

## Not checked

How Playwright writes retried tests into JUnit, and how it writes the `requirement` annotation.
Both are checked on a real report before stage 6.
