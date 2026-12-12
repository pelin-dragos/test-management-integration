# 5. Real Kiwi and virtual Jira in the tests

**Decision.** WireMock serves answers recorded once from a real Jira site; Kiwi runs for real.

**Consequences.** Pull requests need no token. The virtual Jira can drift from the real one.
