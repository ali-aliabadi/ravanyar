---
id: SPEC-0252
title: Filter the private referral list by consent and response status
status: draft
goal: 3
data: none
---

Clients and clinicians can find referrals that are waiting for consent,
shared, accepted, declined, or closed. The filters use the same scope
as the existing list and apply before pagination.

## Acceptance criteria

- [ ] Status choices match the labels shown in the referral list.
- [ ] An expired referral counts as closed before scheduled cleanup.
- [ ] Pagination follows the selected filter. Clearing restores the full
  authorized list.
- [ ] Filtering does not reveal a referral or case content to another account.
