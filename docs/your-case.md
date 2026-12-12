# Your traceability case

`TMS-5`, "Orders of 100 or more ship for free", has no test. Write it.

1. In `sample/tests/test_shop.py`, test `shipping_cost` from `sample/shop.py`, and mark the test
   with `@pytest.mark.requirement("TMS-5")`. Choose the amounts yourself: which three values say the
   most about "100 or more"?
2. Run the two commands in the README. `TMS-5` should read `passed`.
3. Run again with `SAMPLE_BREAK=shipping`. If `TMS-5` still reads `passed`, your values miss the
   defect.

In stage 3 you continue the same case: the story in Jira and the case in Kiwi.
