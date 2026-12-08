---
id: SPEC-0088
title: Let signed-in users flag outdated provider listings
status: draft
goal: 4
data: identifying
---

A signed-in learner or therapist can flag a misleading link or outdated information in
the professional directory. Administrators can find flagged listings without seeing
who reported them.

## Acceptance criteria

- [ ] A user can add or withdraw one flag for the current published service listing.
- [ ] Repeated requests remain idempotent. A stale page cannot flag newly edited details.
- [ ] Administrators can filter to flagged listings and clear flags after review.
- [ ] Editing the listing clears flags attached to the previous details.
- [ ] The provider and public directory see no report count, reporter profile or message.

## Data

- **Stored:** Opaque account and listing UUIDs. No narrative, contact data, time or clinical information is collected.
- **Encrypted:** No identifying or clinical text is stored. The account reference is an opaque ID.
- **Consent:** The user explicitly flags or withdraws their own report.
- **Retention:** Until withdrawal, a listing edit, administrative resolution or account erasure.
- **Access:** The reporter sees their own flag. Administrators see counts only.
- **Sent outside:** Nothing.
