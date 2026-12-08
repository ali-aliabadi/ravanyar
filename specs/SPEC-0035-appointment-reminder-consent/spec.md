---
id: SPEC-0035
title: Let clients choose whether to receive appointment reminders by SMS
status: draft
goal: 2
data: identifying
---

Clients can enable appointment reminders from their account and withdraw that choice later.
Reminders require the current, separate consent. Existing client accounts start with the
option off until they enable it. Confirmation in the app remains available.

## Acceptance criteria

- [ ] A client can turn SMS reminders on and off without changing sign-in SMS or booking access.
- [ ] A client without a current grant or with a withdrawn grant never has their phone opened for a reminder.
- [ ] An enabled client gets a single reminder in the existing delivery window. Duplicate worker runs skip a completed attempt.
- [ ] The message template receives only weekday and time. The phone number only goes to the configured delivery provider.

## Data

- **Stored:** The existing consent ledger records account ID, document ID, version, time granted and time withdrawn.
- **Encrypted:** The recipient’s existing encrypted phone remains protected by the account key and is opened only after authorization.
- **Consent:** Appointment reminder consent is optional and versioned. Withdrawal stops future work once the consent change is saved.
- **Retention:** The consent ledger preserves versions and withdrawal times. Account deletion shreds the phone key and skips subsequent reminders.
- **Access:** Only client accounts can grant the reminder permission for themselves. Phone reads use the existing reminder audit purpose.
- **Sent outside:** After consent, Kavenegar receives the recipient phone, weekday and time. No therapist name, diagnosis or clinical text is sent.
