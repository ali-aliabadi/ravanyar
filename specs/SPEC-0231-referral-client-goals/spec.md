---
id: SPEC-0231
title: Share personal goals with a specific referral recipient
status: draft
goal: 1
data: clinical
---

After opening a referral to an approved specialist, a client can
separately share a snapshot of the goals from their private record.

## Acceptance criteria

- [ ] The client previews the current goals and agrees to share that
  exact text with the named recipient, until the referral expires.
- [ ] Only the client and the approved recipient can see the snapshot.
  A newer profile edit requires a new confirmation to share it.
- [ ] The client can remove the goals share independently. Referral
  closure, expiry and account deletion also remove the snapshot.
- [ ] Background information, medication notes and other referral
  participants receive no additional access.

## Data

- **Stored:** An optional encrypted goals snapshot with consent version and time, attached to the existing referral.
- **Encrypted:** The client's data key and the referral's row-specific associated data seal the goals.
- **Access:** The owning client and approved recipient of that active referral. Recipient reads use the audited referral grant.
- **Consent:** The client separately confirms the preview. A revision check binds the share to the reviewed goals.
- **Sent outside:** None.
- **Retention:** Remove the snapshot on withdrawal of the goals share, referral closure or expiration, or account deletion.
