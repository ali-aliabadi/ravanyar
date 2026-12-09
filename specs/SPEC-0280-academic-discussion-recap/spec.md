---
id: SPEC-0280
title: Share an educational recap after an academic workshop
status: draft
goal: 3
data: identifying
---

# Share an educational recap after an academic workshop

Supports capabilities 10 and 24. After a published workshop linked to a fictional
case or research reading ends, the verified organizer can publish, edit or clear
one short educational recap. The organizer writes general takeaways from the
source material without names, participant quotes or real client cases.

## Acceptance criteria

- The organizer can edit the recap after the workshop ends. Saving shares the recap
  with active attendees whose presence was recorded. Clearing removes it.
- Eligible attendees can reopen it privately from their reservation alongside the
  existing source links. Outsiders and clients whose attendance was not recorded
  cannot read it. Unpublishing the event clears the recap and removes access.
- The recap stays separate from the existing exercise handout and its completion.
- The preview renders plain text. The application sends no copy by email, SMS, or AI.

## Data

- **Stored:** one optional encrypted recap scoped to an existing workshop. It is for
  educational takeaways and must omit real cases, quotations from attendees and names.
- **Encrypted:** the organizer's data key seals the recap with workshop and field AAD.
- **Access:** verified owner edits. Current attendees who attended can read after the
  published workshop ends. Private reads use the existing educational-material grant.
- **Consent:** the organizer chooses to save and sees the audience before saving.
  Participation rules cover reading workshop material. No attendee contribution is shared.
- **Retention:** the organizer can clear the recap. Withdrawal or organizer erasure
  clears the stored content. Cancelling or removing a seat removes its read access.
- **Sent outside:** none.
