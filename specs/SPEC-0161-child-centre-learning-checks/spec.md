---
id: SPEC-0161
title: Record private learning checks for adult child-centre staff
status: draft
goal: 5
data: identifying
---

# Record private learning checks for adult child-centre staff

Source: capability 20, Child-Safe Program.

## Requirements

- The adult staff guide offers a short learning check for its communication
  and publication-privacy modules. Both use fictional situations.
- The server scores an exact module edition and reports correct answers as
  a total. Correctly completing the check records a private completion date.
- Retaking a check preserves a completion for the same edition. A newly
  published edition requires a separate completion.
- The learner can view and clear their completion. Centres, managers and
  other accounts have no access to a learner's results.

## Data

- **Stored:** module code, edition and completion timestamp only after a
  passing check. The submitted answers and failed attempts are not retained.
- **Encrypted:** all completion fields use the learner's account key and
  account-and-field associated data.
- **Access:** the active learner who submits or clears the result. Other
  accounts cannot access it, and reads through the dashboard are audited.
- **Consent:** submitting a check explicitly saves a completion when all
  answers are correct. The learner can clear that result.
- **Retention:** until the learner clears it or erases their account.
- **Sent outside:** none. No child's information, workplace ID or employer
  visibility is collected or sent.
