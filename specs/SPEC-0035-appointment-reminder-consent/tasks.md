---
id: SPEC-0035
---

| Task | Verification |
|---|---|
| Require a current client grant before reading a phone or sending | `test_reminder_consent_is_current_optional_and_withdrawable` |
| Preserve test-mode and duplicate suppression | `test_reminders_like_sign_in_codes`, `test_mock_staging_does_not_send_reminders` |
| Enable and withdraw reminder consent from Account | Firefox smoke with a synthetic client |
