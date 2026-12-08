---
id: SPEC-0154
title: Review unmatched marketplace sandbox payments
status: draft
goal: 4
data: none
---

# Review unmatched marketplace sandbox payments

Source: capability 6, Marketplace & Sponsored Content.

## Requirements

- Marketplace administrators have a separate sandbox review list for verified
  marketplace attempts whose draft expired or no longer matched the catalog.
- Rows show only the random attempt ID and sandbox verification time. The
  administrator can mark a row reviewed, and the same action can be retried.
- The buyer's private receipt reflects review acknowledgment.
- Acknowledgment neither refunds a test payment nor authorizes delivery.
  No item, amount, reference, or buyer data appears in the review list.

## Data

The only new field is an optional review timestamp on an existing sandbox
payment attempt. Existing sensitive fields are never read by the administrator
routes. No additional recipient or third-party disclosure is introduced.
