---
id: SPEC-0228
title: Demonstrate timed access to a priced learning pack
status: draft
goal: 4
data: identifying
---

Allowlisted learners can demonstrate the full priced pack experience
during pre-launch when a learning-pack gateway is unavailable.

## Acceptance criteria

- [ ] The learner explicitly confirms the displayed price and duration.
- [ ] An exact published edition grants temporary access to its lesson and
  worksheet. The synthetic receipt is explicit and carries no gateway data.
- [ ] Repeating the same confirmation returns the same active test receipt.
- [ ] The grant is only usable under the matching allowlisted test account
  while pre-launch is enabled and its access period has not expired.
- [ ] Gateway checkout and reporting for live purchases retain their rules.

## Data

- **Stored:** A synthetic receipt, existing encrypted quote snapshot and access expiry.
- **Encrypted:** The quote and pack identifier use the learner's existing purchase encryption.
- **Access:** Only the learner can view their receipt and access the purchased edition.
- **Consent:** The learner confirms the quoted test price before activation.
- **Sent outside:** None.
- **Retention:** Existing receipt retention and account deletion apply.
