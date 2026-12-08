---
id: SPEC-0013
---

## Approach

Clear the draft and transcript under the same row lock used by confirmation. Retain an empty
marker until expiry so the assistant skips the booking even after consent changes.

## Risks

Confirmation and discard can race. Serialize them on the note row and reject the action
that is invalid for the committed state. The worker must not recreate discarded content.
