---
id: SPEC-0142
title: Catalog product quality review
status: draft
goal: 4
data: none
---

# Catalog product quality review

Source: capability 6, Marketplace & Sponsored Content.

## Problem

People can see which catalog cards are sponsored, but cannot tell whether a book,
course, or educational tool has received a separate catalog quality review.

## Requirements

- An administrator can record or remove a quality review for a book, course, or
  educational tool. The action uses the displayed listing revision.
- Clients see the date and scope of the review on the published product. The
  sponsorship label stays visible independently.
- Editing the product's title, description, named publisher, kind, price, or
  sponsorship clears the previous review. Withdrawing an unchanged listing
  leaves its review available for the next publication.
- Existing products begin without a quality review. Professional service listings
  keep their existing review workflow.
- The quality review indicates that the administrator checked the accuracy and
  clarity of the listing and its educational purpose. It does not establish
  scientific efficacy or permission to sell the product.

## Data

- **Collected:** a timestamp on a public catalog product. The listing revision
  is derived from existing public catalog fields.
- **Purpose:** communicate when an administrator reviewed the product listing.
- **Access:** administrators set or remove it. Clients see the timestamp only
  when the product is published.
- **Retention and deletion:** editing substantive listing details clears it.
  Administrators can remove it at any time. Deleting a product removes it.
- **Sharing:** the feature adds no profile, clinical data, advertiser access,
  outbound request, customer targeting, or tracking.
