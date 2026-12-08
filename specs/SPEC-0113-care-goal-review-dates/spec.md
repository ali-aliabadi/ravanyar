---
id: SPEC-0113
title: Schedule a review of a confirmed care goal
status: draft
goal: 1
data: clinical
---

A treating therapist can add, revise or clear the review day on a care goal.
The client and treating therapist see the saved Tehran date beside the goal.

## Acceptance criteria

- [ ] An authorized therapist can choose a review date within the existing
  60-day planning window.
- [ ] Updating a status through an older editor preserves the review date.
- [ ] A therapist can change or explicitly clear the date.
- [ ] Existing goals and earlier encrypted payloads still render.
- [ ] Goals, dates and state remain scoped to the treating clinician and client.

## Data

- **Stored:** An optional review date in the existing care goal payload.
- **Encrypted:** The existing per-client key and field binding protect the date.
- **Consent:** The therapist confirms the care goal after an appointment.
- **Retention:** Follows the existing goal and account erasure.
- **Access:** The existing client and treating therapist scope, with audited reads.
- **Sent outside:** Nothing.
