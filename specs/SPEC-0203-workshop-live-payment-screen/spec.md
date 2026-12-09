---
id: SPEC-0203
title: Show live workshop checkout and private receipts in the browser
status: draft
goal: 4
data: identifying
---

# Show live workshop checkout and private receipts in the browser

Supports capability 9. The buyer can confirm the published price and workshop
rules, continue through ZarinPal, and see the resulting private receipt.

## Acceptance criteria

- The priced registration button reflects server availability and shows the
  current workshop name, amount and participation rules before opening ZarinPal.
- The browser opens only the approved HTTPS payment host and authority path
  for the advertised gateway. Free registration and sandbox checkout still work.
- Successful gateway returns verify through the private API. A cancelled return
  shows payment status and permits a manual check. Existing receipts stay visible
  if new purchases are paused.
- The buyer can return to the workshop listing to reopen their unexpired hold.

## Data

- **Stored:** No additional data. The API retains the existing seat hold and consent.
- **Encrypted:** Existing receipt encryption and TLS apply.
- **Access:** Only the buyer sees or verifies the receipt.
- **Consent:** The buyer explicitly accepts the price and workshop rules before checkout.
- **Retention:** Existing receipt and account retention apply.
- **Sent outside:** The browser opens the selected ZarinPal authority after confirmation.
