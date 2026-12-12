# Test strategy

## Under test

`tmsync`, which writes into tools a team relies on. A wrong result there is worse than a failed
run: people believe it.

## Risks, by how much they would hurt

| Risk | Level | Covered by | Planted defects |
|---|---|---|---|
| A secret or personal data is sent to Jira or Kiwi | High | redaction tests, one end-to-end leak test | D11, D12 |
| Duplicate bugs, comments, runs or requests | High | publish-twice tests, fingerprint and retry tests | D01–D05 |
| A result is lost or reported as better than it was | High | parser tests on a real report, Kiwi counts | D06, D09, D10 |
| Jira is written when it must not be (pull request, dry run, flaky, broken environment) | High | rule tests | D13–D16 |
| A run cut off half way stays half done | Medium | repair tests | D07, D08 |
| Rate limits and refused sign-in are mishandled | Medium | retry and sign-in tests | D17, D18 |
| The published page shows injected markup | Low | escaping test | - |

## Levels

- **Unit:** pure logic and the rules, against an in-memory Jira or a fake transport. No Docker.
- **Component:** the command line against a real Kiwi TCMS and a WireMock Jira. Kiwi is real
  because it is cheap to run; Jira is virtual because pull requests must not need a token.
- **Proof:** planted defects, so that a passing suite means something.
- **By hand:** publishing to a real Jira project, done during development, not automated.

## Test data

All invented. The Jira answers in `tests/data/jira` keep only listed fields, and a test fails if an
address, an email or an account id appears in them.

## Exit criteria

Lint and types clean; all tests pass on Python 3.12, 3.13 and 3.14; coverage at least 90%; every
planted defect caught.

## Not tested

Jira's behaviour today (only what it answered when recorded), two publishers at once, very large
reports, the limit and repair rules provoked on a real Jira.
