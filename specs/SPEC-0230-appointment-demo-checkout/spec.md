---
id: SPEC-0230
title: Demonstrate appointment checkout with allowlisted staging accounts
status: draft
goal: 1
data: none
---

Show the existing mock checkout for a priced appointment when an
allowlisted client uses pre-launch staging without a payment gateway.
The client confirms the displayed appointment time and amount before
the normal reservation is created.

## Acceptance criteria

- [ ] A priced appointment shows the demo checkout to an eligible client.
- [ ] The demo clearly states that no money is collected and creates a
  normal reservation after the client confirms.
- [ ] Ordinary appointments, rescheduling, and configured payment flows
  continue through their existing screens and endpoints.
