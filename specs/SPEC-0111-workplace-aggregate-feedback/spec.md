---
id: SPEC-0111
title: Collect optional workplace program feedback as a sealed tally
status: draft
goal: 5
data: identifying
---

An admin can open a workplace education program for optional usefulness
feedback. An invited learner can make one deliberate choice about the program.
The program maintains only totals and an opaque mark that prevents retries.

## Acceptance criteria

- [ ] Programs collect feedback only if the admin enables it at issuance.
- [ ] A signed-in invited learner can submit one verified-version choice.
- [ ] A retry leaves totals unchanged. The learner sees whether they already submitted.
- [ ] The stored totals stay encrypted and individual answers cannot be looked up.
- [ ] Retiring the invite closes feedback and removes its opaque submission marks.

## Data

- **Stored:** A sealed pair of integer totals and random-looking, keyed receipts
  scoped to the program. Each receipt records that an eligible account submitted
  and contains no answer, timestamp, or account field.
- **Encrypted:** Each program has an independent tally key wrapped by the existing
  deployment master key. The totals use the program's field binding.
- **Consent:** The learner reads the program's fixed version of the short notice
  and deliberately confirms a one-time usefulness choice.
- **Retention:** Retiring the program deletes submission marks and retains the
  sealed totals for aggregate reporting.
- **Access:** The participant can check their own ability to submit via a valid
  code. This first release exposes no totals to staff or employers.
- **Sent outside:** Nothing.
