---
id: SPEC-0274
title: Show synthetic learning pack activity to catalogue editors
status: draft
goal: 4
data: none
---

# Show synthetic learning pack activity to catalogue editors

Supports capabilities 8 and 21. During pre-launch, an editor can see how many new synthetic
activations a pack has received and their simulated price subtotal.

## Acceptance criteria

- A newly created allowlisted demo activation increments the count and adds its exact price
  in the same transaction. Opening or repeating an active receipt leaves totals unchanged.
- Editors see the activity only under the pre-launch flag. It contains no buyer data,
  receipt identifier, payment reference or gateway totals.
- Counts begin with this feature. Earlier encrypted test receipts remain available to their
  owners without backfilling the aggregate. Gateway payments never affect these counters.

## Data

Two synthetic counters live on the pack. Calculations use the existing quoted price at
confirmation. There is no link to buyers, checkout ciphertext, clinical records or instructors' pay.
