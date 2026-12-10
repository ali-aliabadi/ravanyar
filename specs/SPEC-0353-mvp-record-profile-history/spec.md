---
id: SPEC-0353
title: Show private changes to personal mental-health record fields
status: draft
goal: 1
data: clinical
---

# Show private changes to personal mental-health record fields

Clients can see when they updated or cleared their personal goals, background,
and self-reported medication fields. This supports record change tracking in
MVP capability 3.

## Acceptance criteria

- Initial and subsequent saves show the changed fields and when the save happened. Saving identical values adds no new event.
- The history distinguishes an updated field from a cleared field. History never copies the current or previous text.
- The owner can open the private, paginated history from their record. Other clients and therapists cannot see it.
- Clearing all personal details and erasing the account remove the history. Existing profiles display an empty history until the next change.

## Data

- **Stored:** Owner identifier, event time and encrypted field names and actions. No copy of profile content is stored in the history.
- **Encrypted:** Field names and actions use the owner's key and the history row as associated data.
- **Access:** Only the owner can view these events. Reads use the existing private record grant and audit.
- **Consent:** Saving changes records the modified fields in the owner's private record. It creates no clinician access.
- **Retention:** History is deleted when the owner clears all personal details or erases their account.
- **Sent outside:** None.
