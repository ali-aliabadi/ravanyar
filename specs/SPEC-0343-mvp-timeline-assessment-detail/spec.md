---
id: SPEC-0343
title: Open the selected assessment from the care timeline
status: draft
goal: 1
data: clinical
---

# Open the selected assessment from the care timeline

Clients can open the specific result associated with an assessment event.
This supports the longitudinal care record in MVP capability 3.

## Acceptance criteria

- Each assessment event opens its own result, regardless of its position in the assessment list.
- The detail uses the same client-visible fields as the assessment list and reflects an existing correction. A removed result shows an unavailable state.
- Reads are scoped to the owning client, audited, and sent with `no-store`. The timeline response stays metadata-only.
- The full list and comparison view remain accessible.

## Data

- **Stored:** Nothing new. Use the existing assessment result and opaque identifier.
- **Encrypted:** Clinical content uses the existing per-account encryption.
- **Consent:** The client explicitly opens the result. Existing sharing operations are separate.
- **Retention:** The existing removal behavior applies to the detail view and timeline.
- **Access:** Authenticated owning client, with the existing assessment audit and no therapist-only fields.
- **Sent outside:** Nothing. Existing approved source links retain their referrer policy.
