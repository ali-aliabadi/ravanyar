---
id: SPEC-0079
title: Confirm a private academic session time
status: draft
goal: 3
data: identifying
---

The learner can confirm the exact time their mentor proposed for a 30-minute academic
session. Both participants can see the confirmed time in their private requests.

## Acceptance criteria

- [ ] A stale proposal, unlisted topic or past time cannot be confirmed.
- [ ] A confirmed academic time cannot overlap another confirmed academic session for either participant or a published clinical slot for the mentor.
- [ ] Adding a clinical slot respects the mentor's confirmed academic times.
- [ ] Confirming the same time twice is safe. Changes need a new proposal after cancellation.
- [ ] The mentor can cancel a confirmation. The learner can withdraw the request.
- [ ] This workflow does not create a clinical booking, meeting link, payment, or external notification.

## Data

- **Stored:** Confirmation timestamp alongside the proposal timestamp and opaque participant IDs.
- **Encrypted:** Both new and existing times are timestamps. No names, contact information or clinical text are collected.
- **Consent:** The mentor offers a time and the learner confirms the exact start. Each can cancel the arrangement.
- **Retention:** Removing a confirmation clears the proposal and confirmation timestamps. Account erasure removes the request.
- **Access:** The selected mentor and requesting learner only. Availability checks return a generic conflict.
- **Sent outside:** Nothing.
