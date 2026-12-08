---
id: SPEC-0116
title: Let the client choose a shorter referral access period
status: draft
goal: 3
data: clinical
---

When approving a referral, a client can choose how many days the named
specialist may access the selected material, within the existing fourteen-day
maximum. Approval shows the chosen period.

## Acceptance criteria

- [ ] Approval accepts a term of one to fourteen days. The previous request
  shape still uses fourteen days.
- [ ] The chosen deadline applies to the existing clinical snapshot, question
  and written-opinion permissions.
- [ ] Retrying approval preserves the original deadline.
- [ ] Expiry and withdrawal continue to revoke active access.

## Data

- **Stored:** The existing consent version, shared time, and chosen expiry.
- **Encrypted:** Existing referral materials and opinions stay sealed.
- **Consent:** The client explicitly confirms the recipient, contents and term.
- **Retention:** The chosen deadline ends the same referral access and triggers
  the existing expired-data cleanup.
- **Access:** The existing client, named recipient and separately consented
  original clinician scopes.
- **Sent outside:** Nothing.
