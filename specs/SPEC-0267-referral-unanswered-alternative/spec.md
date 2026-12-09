---
id: SPEC-0267
title: Offer a fresh specialist alternative after unanswered access expires
status: draft
goal: 3
data: clinical
---

# Offer a fresh specialist alternative after unanswered access expires

Supports capability 19. An approved originating therapist can propose a different specialist
when a previously authorised recipient's access expired before they accepted the referral.

## Acceptance criteria

- Only the originating approved therapist can open the alternative procedure. Active shares,
  accepted referrals, client withdrawals and unshared proposals do not qualify by expiry.
- Eligibility survives automatic expiry cleanup. Older records already closed without a
  recorded expiry reason retain their existing behaviour.
- The previous referral stays closed to the recipient. A distinct approved specialist gets a
  fresh pending request with its own client consent. Previous questions, consent, and opinions
  are never copied forward.

## Data

- **Stored:** The existing referral may record the time an unanswered share expired. Fresh
  proposals use the existing session, recipient and encrypted snapshot fields.
- **Encrypted:** Clinical content uses the existing client key and row-bound associated data.
- **Consent:** The client reviews and authorizes any new disclosure in the existing workflow.
- **Retention:** The default expiry removes the existing clinical payload. The timestamp follows
  referral history and account deletion.
- **Access:** Only the approved sender sees the alternative reason. The old recipient loses
  access by their original deadline. Audited access and per-recipient boundaries remain in force.
- **Sent outside:** Nothing.
