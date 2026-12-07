---
id: SPEC-0009
---

## Approach

Link from `frontend/client.js` to the existing profile route using the therapist ID already
in the booking response. Public-profile and slot endpoints still decide what is available.

## Risks

A therapist may have lost approval since the old session. The existing profile route still
refuses access in that case.
