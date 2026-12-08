---
id: SPEC-0047
title: Share workshop joining instructions with registered attendees
status: draft
goal: 4
data: identifying
---

An organizer can save or update private joining instructions for an upcoming workshop.
A client with an active seat can read them in their registrations until the workshop ends.

## Acceptance criteria

- [ ] Only the approved organizer can change instructions for their own active workshop.
- [ ] Only a current attendee can open the text. Withdrawing a workshop, cancelling the seat, or ending the event closes attendee access.
- [ ] Instructions never appear in workshop listings or registration history responses.
- [ ] The text is encrypted, and reading it records an access decision. No automatic notification is sent.

## Data

- **Stored:** Optional sealed joining instructions under the organizer’s key. Instructions may contain location or meeting details supplied by the organizer.
- **Encrypted:** The workshop ID and field location bind the ciphertext to the correct row.
- **Consent:** The organizer chooses whether to save instructions and understands active attendees can open them. A client enrols before receiving access.
- **Retention:** The organizer can clear the field. Account deletion removes the text even if a withdrawal record remains for attendees.
- **Access:** The organizer and currently registered attendees only, with approval and workshop status checked before reads.
- **Sent outside:** Nothing from this workflow is transmitted to a third party.
