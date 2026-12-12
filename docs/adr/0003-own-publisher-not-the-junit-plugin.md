# 3. Our own publisher instead of Kiwi's JUnit plugin

**Context.** The official plugin was sent one report three times: a second send of the same build
made a new run, and reusing the run added the comments again (`docs/stage-1-spike.md`).

**Decision.** Publish through the official `tcms-api` client with our own find-before-create logic.

**Consequences.** Publishing twice changes nothing. We maintain the logic ourselves.
