---
id: SPEC-0176
title: Let authorized staff match unresolved live payments
status: draft
goal: 1
data: identifying
---

# Let authorized staff match unresolved live payments

Supports capability 2. An administrator can see the gateway reference for an
unmatched live appointment payment and look up the corresponding transaction
in the merchant dashboard.

## Acceptance criteria

- The list shows whether a known live payment can be opened. The gateway reference
  is available only after an administrator deliberately opens one outstanding case.
- An eligible case has a confirmed live payment and no linked appointment, its
  review is open, and the account data key still exists. Sandbox cases keep their
  existing support controls.
- Opening details creates an access record. The response exposes only the opaque
  case ID, gross amount, verification time and gateway reference.
- Closing the review or deleting the account removes access to the reference.
  The screen records administrative review without sending a request to the gateway.

## Data

- **Stored:** No new checkout data. Opening the detail uses the existing append-only
  audit log with its own payment reconciliation purpose.
- **Encrypted:** The reference remains sealed under the original customer's data key.
- **Access:** An administrator opening one eligible unresolved payment. Names, phone
  numbers, appointment details and clinical data stay outside the response.
- **Consent:** Before entering live checkout the user is told how an unmatched
  payment reference may be used by Ravanyar payment support.
- **Retention:** Account erasure or completed review closes access to the reference.
  Audit metadata follows its existing append-only policy.
- **Sent outside:** Nothing when using the review screen.
