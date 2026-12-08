---
id: SPEC-0153
title: Verify a marketplace order draft in the payment sandbox
status: draft
goal: 4
data: identifying
---

# Verify a marketplace order draft in the payment sandbox

Source: capability 6, Marketplace & Sponsored Content.

## Requirements

- An active client can start a ZarinPal sandbox checkout for their own fixed
  draft when the existing pre-launch sandbox is enabled and all saved products,
  names and prices still match the current catalog.
- One draft has at most one issued authority. Retrying an in-flight request
  reuses its issued authority within the ten-minute checkout window. A
  failed start with no returned authority can be retried.
- Only a successful server-side sandbox verification records a payment.
  A verified checkout that expired or whose items changed is marked for
  review. The return URL alone never confirms payment.
- The authenticated buyer can open their test receipt. A draft attached to
  an issued checkout remains available with its receipt.
- The flow uses sandbox traffic only. It creates no live charge, inventory
  reservation, shipment, notification to a seller, or fulfillment task.

## Data

- **Stored:** a draft reference, sandbox payment state and timing, plus
  the returned provider values. The amount is derived from the fixed draft.
- **Encrypted:** provider authority and verification reference use the
  buyer's key with row and field binding. Keyed indexes enforce uniqueness.
- **Access:** the active client who owns the draft. Opening the receipt is
  private and contact and purchase data remain outside public catalog views.
- **Consent:** the buyer explicitly confirms the sandbox checkout. The
  separate private draft action alone does not start payment.
- **Retention:** test payment references stay with the draft until account
  erasure, which removes attempts and the snapshot and shreds the client key.
- **Sent outside:** sandbox amount, fixed provider description and a callback
  containing a random attempt ID. No product title, client identity, seller
  information or clinical data is sent.
