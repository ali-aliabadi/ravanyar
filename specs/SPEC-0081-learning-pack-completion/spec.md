---
id: SPEC-0081
title: Track free lesson completion privately by edition
status: draft
goal: 4
data: identifying
---

A learner who has claimed a free learning pack can mark the current lesson complete or
undo that choice. The completion applies to the edition they read.

## Acceptance criteria

- [ ] Only the entitled account can mark or clear its own completion for a published free pack.
- [ ] A stale browser cannot mark a new edition complete.
- [ ] A new edition displays as incomplete until the learner marks it complete again.
- [ ] Removing access or erasing the account deletes the completion.
- [ ] The status is self-reported and remains private to the learner.

## Data

- **Stored:** The completed edition number, if any, on the existing account-bound blind grant.
- **Encrypted:** No plaintext pack association, free text or name. The account-bound grant retains its keyed hash.
- **Consent:** The learner explicitly marks or clears completion.
- **Retention:** While the grant exists. A later completion replaces the previous one.
- **Access:** The signed-in account holder only. No admin roster or third-party analytics.
- **Sent outside:** Nothing.
