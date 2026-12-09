---
id: SPEC-0258
title: Preview a commission split for simulated marketplace orders
status: draft
goal: 4
data: none
---

A staging administrator can enter a hypothetical commission percentage
and preview the split of a seller's current synthetic order subtotal.

## Acceptance criteria

- [ ] Accept an explicit zero to one hundred percent rate in steps of
  one basis point, with no default rate.
- [ ] Show the platform and seller amounts in rials. Round commission
  to the nearest rial, with half a rial rounded up.
- [ ] The preview requires administrator access in pre-launch mode.
- [ ] The rate and result are not saved or used to change orders.
