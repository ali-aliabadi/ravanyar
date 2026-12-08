---
id: SPEC-0138
title: Show consented display names to the verified workshop organizer
status: draft
goal: 4
data: identifying
---

The verified organizer can open a temporary roster with the display names
explicitly shared for their published workshop.

## Acceptance criteria

- [ ] The roster returns only names authorized for that specific workshop.
  Attendees and other organizers cannot open it.
- [ ] It is available only while the workshop is published and has yet to end.
  A withdrawn name or canceled registration disappears immediately.
- [ ] The organizer sees no contact details, account identifiers, participation
  history or names from profile records. Each name read is audited.
- [ ] The browser loads the roster on demand and clears it when closed.

## Data

- **Stored:** Nothing new. Read existing consented display names.
- **Encrypted:** Names remain sealed with the attendee key and seat binding.
- **Consent:** Require current per-seat organizer sharing consent.
- **Retention:** No roster snapshot is written. The original consent retention applies.
- **Access:** Current verified organizer only, with a non-cacheable audited read.
- **Sent outside:** Nothing.
