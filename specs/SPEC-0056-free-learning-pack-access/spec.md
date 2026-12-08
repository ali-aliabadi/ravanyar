---
id: SPEC-0056
title: Let signed-in learners claim free access to a learning pack
status: draft
goal: 4
data: identifying
---

An administrator can offer free access on a reviewed pack. A learner can claim access,
read the lesson in the app and remove access from their account.

## Acceptance criteria

- [ ] Existing previews stay preview-only unless an administrator enables free access.
- [ ] Each signed-in account must claim its own access. Retrying a claim creates one grant.
- [ ] Lesson text is available only to the entitled account while the free pack is published.
- [ ] Removal and account erasure delete the grant. The text is served with `no-store`.

## Data

- **Stored:** Account UUID and an account-bound blind index of the pack UUID. No activity history.
- **Encrypted:** No plaintext pack association. The blind index uses the application key.
- **Consent:** The signed-in learner explicitly claims free access and can remove it.
- **Retention:** Until the learner removes the grant or erases the account.
- **Access:** Only the account holder can claim or use their grant. No participant listing.
- **Sent outside:** Nothing.
