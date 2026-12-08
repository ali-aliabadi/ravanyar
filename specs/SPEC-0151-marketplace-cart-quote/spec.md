---
id: SPEC-0151
title: Verify current totals in the private marketplace cart
status: draft
goal: 4
data: identifying
---

# Verify current totals in the private marketplace cart

Source: capability 6, Marketplace & Sponsored Content.

## Requirements

- The private cart shows current unit prices, line totals and subtotal in
  Iranian rials. A genuine zero price stays zero.
- If any product has been withdrawn or its price is missing, show the problem
  and leave the full subtotal unavailable until the cart is changed or the
  product returns.
- The server provides an opaque revision for a nonempty, fully priced quote.
  A different client cannot reuse it. Changing a product, title, quantity,
  price or public availability invalidates the previous amount.
- The quote creates no purchase, charge, stock reservation, shipment, or
  seller visibility.

## Data

- **Stored:** no new data. The response derives from the existing cart and
  current public product fields.
- **Encrypted:** existing product choices and quantities remain encrypted in
  the owner account. The quote token is a keyed digest scoped to that owner.
- **Access:** only the active client who owns the cart. Responses are uncached.
- **Consent:** viewing the cart requests a private price preview only.
- **Retention:** no quote is saved. The existing cart access audit records the
  read without holding line items or totals.
- **Sent outside:** none.
