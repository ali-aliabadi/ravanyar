---
id: SPEC-0245
title: Offer a private optional check on inclusive play practice
status: draft
goal: 5
data: identifying
---

After the inclusive-play scenario, adult staff can complete a
two-question learning check and keep a private completion date.

## Acceptance criteria

- [ ] The API scores the current check and saves completion only when
  both questions are correct.
- [ ] Only the owning adult learner can view or clear this completion.
- [ ] The existing communication and privacy checks still govern the
  existing printable record. Optional completion does not replace them.

## Data

- **Stored:** The check key, edition and completion time use the existing encrypted adult staff completion field. Individual answers and failed attempts are not retained.
- **Encrypted:** The existing account data key and field-specific associated data seal completion.
- **Consent:** The staff guide explains that submitting correct answers records a private completion. The check is optional and can be cleared.
- **Retention:** The learner can clear the result. Account erasure removes it with the existing completion field and key.
- **Access:** The active owning adult learner. No view for employers, centre administrators, or other accounts.
- **Sent outside:** None.
