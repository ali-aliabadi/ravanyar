---
id: SPEC-0045
---

| Task | Verification |
|---|---|
| Reserve capacity transactionally and allow owner cancellation | `test_workshop_seats_are_scoped_idempotent_and_available_after_cancellation` |
| Prevent two clients from taking the last available seat | Two concurrent API requests against disposable Postgres |
| Keep clients informed when a published event is withdrawn | `test_workshop_withdrawal_preserves_client_cancellation_record` |
| Show reservation and cancellation in the workshop screen | Firefox smoke with a synthetic workshop |
