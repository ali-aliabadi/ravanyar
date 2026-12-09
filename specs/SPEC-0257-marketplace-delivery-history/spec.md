---
id: SPEC-0257
title: Find simulated orders by delivery or cancellation status
status: draft
goal: 4
data: none
---

Marketplace staff can use the delivery queue to find orders awaiting
dispatch, in transit, delivered, or cancelled.

## Acceptance criteria

- [ ] Staff can filter before pagination and clear the filter.
- [ ] Cancellation history shows the receipt identifier and dates.
  Cancelled orders have no dispatch action.
- [ ] Existing delivery actions keep their permissions and transitions.
- [ ] No buyer details are added to the queue.
