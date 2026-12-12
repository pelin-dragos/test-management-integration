# 6. Writing bugs is opt-in

**Decision.** Without `--open-bugs`, Jira is only read. With it on a GitHub pull request, the
command refuses.

**Consequences.** A forgotten flag costs a missing bug, not a flood of them. On other CI systems
only the flag protects.
