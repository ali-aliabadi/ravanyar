---
id: SPEC-0108
title: Surface unmatched learning-pack sandbox payments for review
status: draft
goal: 4
data: identifying
---

An admin can acknowledge a verified sandbox payment that did not issue lesson
access. The learner's receipt shows that the case was acknowledged.

## Acceptance criteria

- [ ] The review queue contains verified unmatched sandbox payments awaiting review.
- [ ] Admins see a purchase identifier and its verification time.
- [ ] Acknowledging an item removes it from the queue and records review on the
  learner's existing receipt. An acknowledged item still has review status.
- [ ] Scope distinguishes administrative acknowledgment from a purchased lesson grant.

## Data

- **Stored:** A review timestamp on the existing sandbox purchase.
- **Encrypted:** The learner's offer and gateway data remain sealed under their key.
- **Consent:** The learner already initiated sandbox checkout. Acknowledgment
  sends nothing to the provider or to external recipients.
- **Retention:** Review follows purchase retention and buyer erasure.
- **Access:** Admins see only the review identifier and time. The buyer can see
  the acknowledgment on their private receipt.
- **Sent outside:** Nothing.
