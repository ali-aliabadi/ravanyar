---
id: SPEC-0288
title: Record when a specialist finishes reviewing a referral
status: draft
goal: 3
data: identifying
---

# Record when a specialist finishes reviewing a referral

Supports capabilities 17 and 19. The approved specialist who accepted a routine
referral can record when their review finishes. The client and sending clinician
see that timestamp in the detail and can filter the referral list by completed
review. A completed review is a workflow milestone.

## Acceptance criteria

- Only the assigned reviewer with an active share can mark an accepted referral
  reviewed. A repeated action keeps the first recorded time.
- Existing consent, expiry, access to notes and any written opinion are unchanged.
  Clients can still withdraw. The client and sender can see when review finished
  after access closes. A reviewed referral is no longer in the decline path.
- It introduces no notes, diagnosis, urgency classification or notification.

## Data

- **Stored:** one optional review completion timestamp on the existing referral.
- **Encrypted:** no new text or identifying fields. Existing clinical data keeps
  its client-scoped encryption.
- **Access:** the original participant visibility rules govern the timestamp.
- **Consent:** recording completion requires an active, accepted client grant.
- **Retention:** existing referral erasure rules apply. Access closure retains
  the timestamp as metadata for the client and sender.
- **Sent outside:** none.
