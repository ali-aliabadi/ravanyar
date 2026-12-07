---
id: SPEC-0016
---

| Task | Acceptance check |
|---|---|
| Require scope and version for processing | `test_assistant_joins_only_with_both_consents` and scoped authorization tests |
| Withdraw scoped consent and clear unconfirmed data | Integration tests check consent reads, role ownership, processing eligibility, retry and cleanup behavior. |
| Add independent consent UI to the call flow | Firefox with two synthetic parties. Check that each decision is opt-in, joining still works without it, and the grant can be withdrawn in the call. |
