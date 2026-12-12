# Stage 1: foundation and spike

Run on 2026-12-12, Windows 11, Docker Engine 29.9.3.

## Kiwi TCMS

| Measure | Result |
|---|---|
| Fresh setup, images already pulled | 73 s |
| Restart with existing data | 43 s |

Both images are pinned by digest in `compose.yaml`. Three things a fresh instance needed:

- **Certificate.** The one in the image names a build host, not `localhost`. The setup script issues
  its own with `trustme`; TLS verification stays on.
- **Classification.** There is none, and a product cannot be created without one.
- **Client configuration.** The JUnit plugin reads only `~/.tcms.conf`, so it is run with a private
  home under `.local/`; the user's own file is not touched.

## The official JUnit plugin, one report sent three times

| After | Cases | Plans | Runs | Executions | Comments |
|---|---|---|---|---|---|
| First send | 3 | 1 | 1 | 3 | 3 |
| Second send, same build | 3 | 1 | **2** | **6** | **6** |
| Third send, `TCMS_RUN_ID` of the second run | 3 | 1 | 2 | 6 | **9** |

Cases and plans are reused. A second send of the same build creates a new run, and reusing a run
adds the comments again. **The plugin does not keep rule 2** (running twice changes nothing).

**Proposal for stage 3:** our own publisher on `tcms-api`, which finds the run by its build before
creating one and comments only when a result changed.

## Jira

`scripts/spike_jira.py` (replaced by `src/tmsync/jira.py` in stage 3) creates one bug, only if none carries its label, and measures how long
search takes to see it. Tested against a fake transport, then run on a real Jira Cloud site in a
company-managed Scrum project (`TMS`, which has the `Bug` type).

| Measure | Result (one run) |
|---|---|
| First run | created `TMS-1`; search saw it after 0.4 s |
| Second run | nothing created |
| Rate limit reported in headers | burst policy, 100 requests per 1 s |

One measurement does not bound the search lag, so stage 3 still remembers the bugs it created in
the same run. Other limits of the free plan were not checked.

Seen on the real site with a refused token: `/rest/api/3/myself` answers 401, but
`/rest/api/3/project/search` answers **200 with an empty list**. A publisher that only searched
would conclude that no bug exists yet, so it checks the sign-in first.
