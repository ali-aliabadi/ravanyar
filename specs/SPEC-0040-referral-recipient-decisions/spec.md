---
id: SPEC-0040
title: Let a receiving therapist respond to a consented referral
status: draft
goal: 3
data: clinical
---

The therapist named in a consented routine referral can accept it for review or decline it.
The client and sending therapist can track the reply. Declining closes access immediately
and removes the stored shared summary. Acceptance does not extend the client’s consent.

## Acceptance criteria

- [ ] Only the named, approved recipient can respond while the specific grant is active.
- [ ] Accepting is idempotent and leaves the existing expiry and withdrawal controls in effect.
- [ ] Declining removes the shared copy and recipient access. The client and sender can see the outcome.
- [ ] The workflow is for routine, asynchronous review and sends no outside notifications.

## Data

- **Stored:** Acceptance time or the declined status and close time on the existing referral.
- **Encrypted:** The shared summary keeps the existing client-protected encryption until withdrawal, decline or expiry.
- **Consent:** Only the existing named, versioned client grant permits reading or responding. Acceptance does not create a new grant.
- **Retention:** Decline removes the snapshot immediately. Account deletion removes the referral data.
- **Access:** The recipient sees only active grants. The client and sender can read the resulting status. Summary reads use the existing access log.
- **Sent outside:** No referral decisions or contents leave Ravanyar.
