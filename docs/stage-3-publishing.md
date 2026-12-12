# Stage 3: publishing

2026-12-12, on the local Kiwi TCMS and a real Jira Cloud project (`TMS`), with the sample report
(7 tests, 2 failures, 1 flaky).

## Publishing the same build again

| Publish | Kiwi | Jira |
|---|---|---|
| build `demo-1`, first | 7 results written | 2 bugs created |
| build `demo-1`, again | 7 unchanged | both unchanged |
| build `demo-2`, first | new run, 7 written | a comment on each bug |
| build `demo-2`, again | 7 unchanged | both unchanged |

One bug was read back: it has the excerpt attached, a link to its story and two labels, one of
them the fingerprint.

## How "the same" is decided

- **Run:** by plan (product and version) and build id.
- **Case:** by test id. **Result:** written only if the status differs.
- **Bug:** by a label holding a hash of the test id and the first line of the error, with ids,
  addresses, paths and numbers removed. A done bug is not reused: the failure gets a new one.
- **Comment:** skipped if the bug already has a line `Build: <id>`.

## Found on the way

- `SSL_CERT_FILE` replaces the trusted authorities of the whole process: trusting Kiwi's local
  authority that way broke the connection to Jira. Kiwi now gets its own TLS context.
- The first recording kept the site address, inside the `content` field of an attachment answer. It
  was removed before any commit, and `tests/test_recorded.py` now fails on any address.

## The virtual Jira

`scripts/record_jira.py` saved the real answers in `tests/data/jira`, keeping only listed fields.
The component tests serve them from WireMock and use the real Kiwi. They show that the publisher
works with answers of this shape, not that Jira still answers so: record again to check.

## Left for stage 4 (done: see [stage 4](stage-4-rules.md))

- Bugs are opened from any branch; there is no mass-failure limit.
- Failure text goes to Kiwi and Jira unredacted. So far it has only been invented data.
- A failure between creating a bug and attaching or linking it is not repaired by the next run.
- No retry on rate limits.
- Two publishing jobs at the same time could both create a bug; CI will run one at a time.
