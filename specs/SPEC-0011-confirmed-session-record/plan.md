---
id: SPEC-0011
---

## Approach

Filter the client's existing appointments by the confirmed-summary flag. Share the existing
summary control from booking history and use its authorized endpoint for every read.

## Risks

Clinical summary bodies must never be prefetched or cached. Check the existing authorization
tests, add a cache-header assertion, and verify that the browser reads the summary on demand.
