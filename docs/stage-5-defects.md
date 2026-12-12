# Stage 5: planted defects

2026-12-12. Catalogue in `defects/catalogue.py`, runner in `scripts/prove_defects.py`, results in
[planted-defects.md](planted-defects.md): 18 of 18 caught on the first run.

## What a catch means here

The named tests pass on the unchanged code, then **every one of them** fails with the defect in.
A failure caused by broken code (syntax, import or name error) does not count, and neither does a
test that was skipped or not found. It does not prove that each failed for the exact reason named.

## Found while writing the catalogue

No test would have noticed if `publish` had stopped checking the Jira sign-in: the check itself was
tested, not that it is called. A test was added before the first run.

## What the number does not say

The defects and the tests were written by the same author, who knew the code. 18 of 18 shows that
these tests can fail for these mistakes, not that no mistake can get through.
