---
id: SPEC-0097
title: Offer limited-duration free access to a learning pack
status: draft
goal: 4
data: identifying
---

An editor can set an optional access period for a free learning pack. A learner can
see the period before claiming and the end date after claiming. When a period ends,
the learner can request a new grant if the pack is still offered for free.

## Acceptance criteria

- [ ] Free packs can grant indefinite access or access for 1–365 days.
- [ ] A retry during an active grant does not extend it. Edits and new editions do not retroactively change grants.
- [ ] Expiration prevents server reads of lesson text and completion writes.
- [ ] Expired access can be removed or claimed again while the pack is available for free.
- [ ] Earlier indefinite grants and preview-only packs still work as before.

## Data

- **Stored:** A public duration on the pack and an optional private expiry date on the existing account-bound blind grant.
- **Encrypted:** The existing keyed grant hides the pack association. The new values are a duration and timestamp.
- **Consent:** The owner explicitly claims access after seeing the duration and can remove it at any time.
- **Retention:** Until replacement, grant removal or account erasure.
- **Access:** Expiry details are visible only to the account that claimed the pack.
- **Sent outside:** Nothing.
