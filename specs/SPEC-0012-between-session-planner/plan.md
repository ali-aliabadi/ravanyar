---
id: SPEC-0012
---

## Approach

Store one encrypted payload per exercise, tied to the existing booking. List only entries scoped
to the signed-in client or the therapist's selected booking. Serialize a completion update on its
exercise row and assignment against deletion of either account. Use the existing bearer and
current consent rules.

## Risks

Free text and completion are clinical data. Review the encrypted payload, authorization on
both routes and resource lookups, and record deletion. The schedule shows a finished time and
does not attest that either participant attended.
