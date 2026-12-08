---
id: SPEC-0150
title: Link catalog products to a seller page
status: draft
goal: 4
data: none
---

# Link catalog products to a seller page

Source: capability 6, Marketplace & Sponsored Content.

## Requirements

- A marketplace administrator can assign a published seller page to an
  unpublished book, course, or educational product, or clear the link.
- The public product links to the seller page only while the profile is
  published. The seller page lists that seller's published products with
  their usual sponsorship disclosures and cart behavior.
- The link is optional. Old listings keep their entered seller name, and
  unlinking or withdrawing the seller page does not hide the product.
- Professional service listings cannot be linked. Assigning a different
  seller page clears the previous catalog quality review.
- A seller profile or product association does not grant access to users,
  carts, clinical data, transactions, or marketplace administration.

## Data

An optional foreign key links two public catalog records. No client, contact,
or health data is added, tracked, or shared.
