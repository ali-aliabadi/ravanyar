---
id: SPEC-0090
title: Let clients choose when to receive an appointment reminder
status: draft
goal: 1
data: identifying
---

Clients who opt into appointment SMS can choose a reminder window of 24 hours or
2 hours before a session. The existing worker sends at most one reminder per booking.

## Acceptance criteria

- [ ] Existing accounts keep the 24-hour window. Clients can switch between the two supported options.
- [ ] Changing timing never grants SMS consent. Only current opt-in and active bookings are eligible.
- [ ] The worker checks timing again before sending. A change after sending does not create a repeat.
- [ ] No additional information reaches the SMS provider.

## Data

- **Stored:** A two-value reminder timing preference on the account.
- **Encrypted:** The preference stores a number of hours. The existing phone remains encrypted.
- **Consent:** The client chooses timing separately from the existing optional SMS consent.
- **Retention:** Reset to the default on account erasure.
- **Access:** The account holder and the existing reminder worker only.
- **Sent outside:** The same telephone number, weekday and time as the existing opt-in flow.
