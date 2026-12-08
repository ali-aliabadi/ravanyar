---
id: SPEC-0086
title: Track a workshop follow-up exercise privately
status: draft
goal: 4
data: identifying
---

After a workshop ends, an attendee can revisit its exercise handout and mark that
edition complete. The attendee can clear the mark or finish a later edition.

## Acceptance criteria

- [ ] Only the signed-in attendee with recorded attendance can use the follow-up control after a published workshop ends.
- [ ] Reading the exercise and the current completion state returns the same handout edition.
- [ ] Updating or removing the handout makes a previous completion stale.
- [ ] The organizer cannot read an attendee's completion. No response text is collected.

## Data

- **Stored:** An optional keyed identifier for the completed handout version on the existing reservation.
- **Encrypted:** The handout keeps its existing organizer-key encryption. The completion contains no plaintext handout association, identity or response.
- **Consent:** The attendee explicitly marks or clears completion.
- **Retention:** Until the mark is cleared or replaced, or the attendee account and reservation are deleted.
- **Access:** Only the attendee with recorded attendance and existing handout access.
- **Sent outside:** Nothing.
