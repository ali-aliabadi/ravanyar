---
id: SPEC-0328
title: Save private academic study progress
status: draft
goal: 3
data: identifying
---

# Save private academic study progress

Learners can keep track of which fictional case discussions and research notes
they have studied. This supports capabilities 10 and 24.

## Acceptance criteria

- Each case and research note offers a deliberate study mark to a signed-in learner.
- Marks persist across visits and devices for the same account, and each mark can be removed.
- Merely opening a case or an article creates no study mark. Teachers and other accounts cannot read a learner's study marks.
- The existing workshop attendance, learner feedback, and Explore progress are independent.

## Data

- **Stored:** A bounded set of catalog identifiers for explicit marks.
- **Encrypted:** The learner's data key protects the set with account and field binding.
- **Consent:** Each mark is an explicit and reversible action.
- **Retention:** Removing the final mark clears the field. Account deletion removes the field and key.
- **Access:** Only the signed-in learner can read or update their marks. Decryption has an access audit.
- **Sent outside:** Nothing.
