---
id: SPEC-0143
title: Private marketplace cart
status: draft
goal: 4
data: identifying
---

# Private marketplace cart

Source: capability 6, Marketplace & Sponsored Content.

## Requirements

- A signed-in client can save a published catalog product to their own cart,
  revisit it across devices, edit its quantity, and remove it.
- Adding the same item again preserves its chosen quantity. The cart holds
  up to 20 distinct products, each with a quantity from one through nine.
- The cart reads current public prices. An unpublished product appears only
  as unavailable and can always be removed. Professional-service listings
  cannot be saved to the cart.
- The cart does not take payments, reserve stock, create an order, or disclose
  which items a client saved to any administrator or merchant.

## Data

- **Stored:** account-linked product IDs and quantities.
- **Encrypted:** both fields use the client's data key and are bound to the
  account row and cart field because health-related interests are personal.
- **Purpose:** maintain a client-initiated cart across sessions and devices.
- **Access:** the active client who owns the cart. Decryption uses the existing
  access log with a dedicated purpose. Private cart responses are not cached.
- **Consent:** the client explicitly chooses to add each product, and can
  remove it at any time. There is no consent grant to a third party.
- **Retention:** until removed by the client or until account
  deletion. Removing the last item clears the ciphertext from the account.
  Account deletion clears the ciphertext and shreds its key.
- **Sent outside:** no third party, employer, clinic, or seller receives the cart.
