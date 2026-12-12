# 1. Kiwi TCMS, run locally, as the test management tool

**Context.** TestRail and Xray offer trials only. CI must run against the tool indefinitely.

**Decision.** Kiwi TCMS (open source) in Docker, real both locally and in CI.

**Consequences.** Anyone can run everything without an account. Kiwi appears in fewer job ads than
TestRail (an assumption, not measured); the ideas (run, case, execution) carry over.
