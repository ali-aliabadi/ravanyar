---
id: SPEC-0119
title: Publish workshop prices in rials
status: draft
goal: 4
data: none
---

Verified organizers can set an optional rial price while editing a workshop
draft. Attendees can distinguish free seats from priced listings in discovery.

## Acceptance criteria

- [ ] An organizer can add or clear the price in their own draft.
- [ ] An older editor that omits the field preserves a draft's price.
- [ ] When published, the price is visible and follows existing listing locks.
- [ ] The existing free reservation action rejects priced listings. The page
  explains that paid registration is unavailable until checkout is enabled.
- [ ] Existing free listings and their registration flows continue unchanged.

## Data

The optional rial amount is offer information. It is visible on the
organizer's own drafts and on published listings. No payment, attendee
information or outside transfer is added by price publication.
