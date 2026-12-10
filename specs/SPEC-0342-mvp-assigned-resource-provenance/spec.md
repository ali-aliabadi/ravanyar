---
id: SPEC-0342
title: Show source provenance on therapist-assigned resources
status: draft
goal: 2
data: clinical
---

# Show source provenance on therapist-assigned resources

Therapists can inspect an educational resource in the assignment form before
sharing it. The client sees the same date and author information in their
assigned Explore view. This supports MVP capability 4.

## Acceptance criteria

- A selected resource shows its publisher, audience, available author and publisher date, Ravanyar editorial review status, description and a source link.
- Changing or clearing the selection updates the preview. Previewing does not create an assignment, and text-only assignments behave as before.
- The client's existing assigned-resource card shows the same provenance and review status. The editorial label describes catalog review.
- External resource and credit links omit referrers. Existing assignment and withdrawal authorization is unchanged.

## Data

- **Stored:** Nothing new. Assignment records still use the existing fields.
- **Encrypted:** The exercise payload retains its current encryption. Catalog provenance is public metadata.
- **Consent:** The therapist explicitly submits an assignment. Previewing only displays the catalog.
- **Retention:** No preview or browsing history is saved by this change.
- **Access:** The client still uses the existing scoped assignment endpoint. Catalog review does not expose reviewer identity.
- **Sent outside:** An explicit source-link click can open the original publisher without an assignment reference or referrer.
