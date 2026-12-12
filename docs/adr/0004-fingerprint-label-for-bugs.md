# 4. A fingerprint label identifies a bug

**Decision.** A Jira label holds a hash of the test id and the first line of the error, without
ids, addresses, paths and numbers. An open bug with the label is reused; a done one is not.

**Consequences.** No database of our own. Two different errors that differ only in numbers share a
bug. Jira search may lag, so only one publishing job should run at a time.
