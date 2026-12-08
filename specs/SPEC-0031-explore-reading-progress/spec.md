---
id: SPEC-0031
title: Save private reading progress and feedback in Explore
status: draft
goal: 2
data: clinical
---

Clients can explicitly mark a catalog resource as read and record optional feedback on whether
it was useful. They can clear the feedback or undo the reading mark. The marks follow the
account and never affect the catalog's public rating or imply a treatment outcome.

## Acceptance criteria

- [ ] Opening a resource does not record a visit or completion.
- [ ] Clients can record and undo completion and optional feedback on catalog resources.
- [ ] Saved progress survives navigation. Topic filtering and preferences remain independent.
- [ ] Only the owner can read or change their saved progress.

## Data

- **Stored:** Catalog IDs and optional feedback for the resources the client marks as read.
- **Encrypted:** One sealed mapping under the client's key, bound to their account.
- **Consent:** Saving completion or feedback is an explicit client action.
- **Retention:** Undo removes the specific record. Account deletion removes the entire mapping
  and shreds its key.
- **Access:** Owner only. Progress reads are non-cacheable and audited.
- **Sent outside:** No progress, feedback or implied outcomes go to any external party.
