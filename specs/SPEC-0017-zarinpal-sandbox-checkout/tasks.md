---
id: SPEC-0017
---

| Task | Acceptance check |
|---|---|
| Lock slot availability | Postgres tests verify a hold blocks another checkout, old direct booking, moving into the slot and removing it. |
| Verify gateway payment server-side | Mocked gateway integration tests verify source amount, owner isolation, successful retry and late-payment handling. |
| Add browser return flow | Firefox with a simulated gateway verifies the displayed price, allowlisted redirect and server-derived result. |
