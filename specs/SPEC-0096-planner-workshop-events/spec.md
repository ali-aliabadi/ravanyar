---
id: SPEC-0096
title: Show active workshop reservations in the private weekly planner
status: draft
goal: 2
data: identifying
---

Reserved workshops appear in the client's existing weekly planner, alongside their
appointments, academic sessions and exercise due dates.

## Acceptance criteria

- [ ] An authenticated client sees only their own active seats in the chosen Tehran week.
- [ ] Cancelling a seat or withdrawing the workshop removes the entry.
- [ ] The agenda shows the start time and a generic workshop label with a link to private reservations.
- [ ] No attendee, organizer, group or private handout details appear in the agenda.

## Data

- **Stored:** Nothing new. Reads the scheduled time through the current reservation.
- **Encrypted:** No identifying or clinical text is included in the agenda response.
- **Consent:** The client explicitly chooses to reserve the workshop using its existing flow.
- **Retention:** Follows the existing reservation and account erasure rules.
- **Access:** The authenticated client who reserved the seat only.
- **Sent outside:** Nothing.
