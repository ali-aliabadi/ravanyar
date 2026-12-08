---
id: SPEC-0044
title: Let approved therapists publish upcoming educational workshops
status: draft
goal: 4
data: identifying
---

Approved therapists can draft, edit, publish and withdraw educational workshop listings.
Clients can browse published upcoming workshops, see the organizer and find the date,
format and advertised capacity.

## Acceptance criteria

- [ ] A therapist with an approved profile can create, edit and publish their own draft.
- [ ] Clients see future listings only after publication. They see no withdrawn listings or drafts.
- [ ] Only the owner can change a listing. Listings disappear if the owner account is removed or loses approval.
- [ ] A workshop starts in the future, lasts a positive period, and has a bounded capacity.
- [ ] The current release covers discovery and publication. Registration and payments have their own workflow.

## Data

- **Stored:** Opaque organizer ID and publishable educational listing fields. The listing refers to the approved organizer’s existing public profile.
- **Encrypted:** No attendee or clinical information is collected. Listing fields are written for publication.
- **Consent:** The organizer explicitly publishes the listing. Drafts are owner-only.
- **Retention:** Account deletion removes the organizer’s listings. Withdrawing removes the listing from discovery immediately.
- **Access:** Only the organizer manages a draft. Signed-in clients can read future published listings from active, approved organizers.
- **Sent outside:** No listing or account information goes to an outside provider.
