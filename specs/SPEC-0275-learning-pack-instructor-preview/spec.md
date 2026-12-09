---
id: SPEC-0275
title: Preview a hypothetical instructor share of synthetic learning pack activity
status: draft
goal: 4
data: none
---

# Preview a hypothetical instructor share of synthetic learning pack activity

Supports capabilities 8 and 21. An administrator can split a pack's synthetic activation
subtotal into a hypothetical platform share and the remainder for the instructor.

## Acceptance criteria

- The pre-launch editor uses the current synthetic pack subtotal. It requires an explicit
  percentage from zero to one hundred with two decimal places and rounds half a rial up.
- Only administrators can calculate it. The report displays exact whole rials.
- Calculation saves no chosen rate, contract, payout, or order change. The seller preview
  keeps the same interface, input bounds and rounding.

## Data

Read only the existing synthetic subtotal. No buyer data, receipt, payment reference or
real revenue is used or stored.
