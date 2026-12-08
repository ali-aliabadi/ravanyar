---
id: SPEC-0169
title: Collect anonymous workplace training priorities
status: draft
goal: 5
data: identifying
---

# Collect anonymous workplace training priorities

Supports capability 12. A programme editor can invite participants to choose a
preferred training topic from a fixed list. This is educational planning, with
no assessment of a person or their workplace performance.

## Acceptance criteria

- An editor can enable the optional question when creating a programme invite.
- An invited, signed-in client can make one deliberate selection for the current
  notice version. A retry does not add a second vote or change the first choice.
- The service stores no individual vote alongside an identity or receipt.
- Closing the invite stops new votes and clears submission receipts.
- This increment does not display vote totals. Responses are not shared with an employer.

## Data

- **Stored:** The programme holds a sealed tally. A receipt is a blinded programme
  and account marker containing no answer, identity, or timestamp.
- **Encrypted:** An independent programme key seals the tally and is wrapped by the
  deployment key. Receipt values use a separate keyed namespace from usefulness feedback.
- **Access:** The invited client can see whether they submitted using a valid invite.
  No administrator, participant or employer endpoint exposes raw votes or totals.
- **Consent:** A participant deliberately confirms a choice after reading the survey
  notice and can skip the question. The notice explains that a vote cannot be
  individually edited after it is added to the anonymous tally.
- **Retention:** Receipts are discarded at invite closure. The encrypted aggregate
  retains no response history.
- **Sent outside:** Nothing.
