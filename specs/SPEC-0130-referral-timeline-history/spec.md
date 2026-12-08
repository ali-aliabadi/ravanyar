---
id: SPEC-0130
title: Include client-approved referral access in the private timeline
status: draft
goal: 1
data: clinical
---

The client can see when a specialist referral was shared and when access
ended. Both items link to the original referral details screen.

## Acceptance criteria

- [ ] Referral events begin only after the client approved sharing.
- [ ] The timeline shows the earlier of closure and expiration as the end of
  access, even if the expiry cleanup has yet to run.
- [ ] The timeline includes only event type, time and owner-scoped identifiers.
  The referral's existing controls still govern any detail or snapshot read.
- [ ] Deleted referrals disappear from the timeline.

## Data

- **Stored:** Nothing new. The timeline projects existing referral metadata.
- **Encrypted:** Existing snapshot, question and opinion encryption remains in effect.
- **Consent:** The timeline reads the client's own referral permissions.
- **Retention:** Existing referral retention and account-deletion rules apply.
- **Access:** Client only. Timeline reads are audited and non-cacheable.
- **Sent outside:** Nothing.
