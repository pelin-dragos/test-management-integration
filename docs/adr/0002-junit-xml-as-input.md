# 2. JUnit XML as the only input

**Decision.** Read JUnit XML, not a pytest plugin.

**Consequences.** pytest, Playwright, k6 and Java tools can feed it. Only what the format carries
is known: Playwright's flaky tests arrive as passes.
