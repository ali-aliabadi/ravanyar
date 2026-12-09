---
id: SPEC-0323
title: Give a workshop follow-up a shared due date
status: draft
goal: 2
data: identifying
---

# Give a workshop follow-up a shared due date

Organizers can set a shared due date for the follow-up handout. This serves the
group activity and deadline requirements in MVP capability 11.

## Acceptance criteria

- The organizer can add or clear a Tehran due date on a nonempty handout. A
  deadline is on or after the date the workshop ends.
- Eligible attendees see the date in their private follow-up. The date is
  guidance and does not prevent an attendee from completing the exercise later.
- Changing the date alone preserves completion. Text changes still create a new
  revision. Clearing the handout removes the date.
- A draft workshop moved past its previous deadline drops that deadline.

## Data

- **Stored:** One optional date on the existing workshop. It applies to the whole group.
- **Encrypted:** Handout text retains its existing encryption. The deadline is group scheduling metadata.
- **Consent:** Existing organizer and attendee access restrictions apply. Completion remains private to its owner.
- **Retention:** The deadline follows the handout and clears when the organizer's data is removed.
- **Access:** The organizer and eligible attendees through the existing follow-up access path.
- **Sent outside:** Nothing.
