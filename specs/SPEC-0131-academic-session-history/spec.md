---
id: SPEC-0131
title: Preserve ended academic sessions and allow follow-up bookings
status: draft
goal: 3
data: identifying
---

The learner and mentor keep the original academic appointment in their request
history after its confirmed time ends. The learner can send a new request to
the same listed mentor.

## Acceptance criteria

- [ ] A confirmed session is marked ended once its scheduled window closes.
  The label does not make a statement about attendance.
- [ ] The earlier time remains visible and cannot be cancelled or overwritten
  after the window closes.
- [ ] An ended session does not block a new request. Retry and duplicate
  protection still apply to a currently open request.
- [ ] Existing participant scope and erasure behavior apply to past sessions.

## Data

- **Stored:** Existing opaque participant relations, schedule and one ended state.
- **Encrypted:** The existing schedule stores only opaque references, fixed
  workflow state and timestamps. No identifying or clinical text is added.
- **Consent:** Original confirmation remains attached to the appointment.
- **Retention:** Existing account-erasure rules delete academic requests.
- **Access:** Only the existing learner and mentor can view their own history.
- **Sent outside:** Nothing.
