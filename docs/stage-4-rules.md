# Stage 4: rules and failures

2026-12-12.

## When Jira is written

| Situation | What happens |
|---|---|
| no `--open-bugs` (the default) | Kiwi records the results; Jira is only read |
| `--open-bugs` on a pull request (`GITHUB_EVENT_NAME`) | refused |
| flaky test | no bug, no comment |
| more than `--max-new-bugs` (5) new failures | one "Environment broken" bug |
| a done bug | left alone; the failure gets a new one |

The pull request guard reads GitHub's variable; on another CI the flag alone decides.

## Redaction

Results are redacted as they are read: known secrets (the Jira token, the Kiwi password), bearer
and basic headers, JSON web tokens, common key formats, `password=`-style values, private keys,
email addresses and the user name in home paths. It covers the test id too. It recognises
patterns, so it cannot promise to catch every secret.

## Failures half way

| Failure | What the next run does |
|---|---|
| Jira answers 429 | waits as long as asked, at most 60 s, up to 4 attempts |
| gateway error on a read | tries again |
| gateway error on a write | does not repeat it: it may have happened |
| stopped between creating, attaching and linking | the `tmsync-incomplete` label marks the bug; what is missing is added |
| stopped between a Kiwi result and its comment | the comment is added |

## Not covered

- Two publishing jobs at the same time can both create a bug. CI must run one at a time (stage 6).
- A write lost to a timeout is found again only if it created a bug; a lost comment is sent by the
  next run of the same build.
- The limit, the grouping and the repairs were tested on stand-ins, not provoked on the real Jira.
