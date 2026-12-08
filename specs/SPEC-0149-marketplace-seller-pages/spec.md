---
id: SPEC-0149
title: Public marketplace seller pages
status: draft
goal: 4
data: none
---

# Public marketplace seller pages

Source: capability 6, Marketplace & Sponsored Content.

## Requirements

- Marketplace administrators can draft, edit, publish, and withdraw a profile
  for a publisher, educator, clinic, or vendor.
- Signed-in marketplace visitors can browse published profiles by kind and
  open a dedicated page. Only the public display name, kind and description
  appear, with no email, phone, owner account, or customer data.
- The edit form explicitly calls for public business information. The page
  contains no clinical record, seller login, credential claim, or reviews.
- Existing marketplace listings continue to use their current names. Linking
  listings to a seller profile is a separate publishing operation.

## Data

Profiles contain only administrator-curated public business descriptions,
category, opaque UUID, and dates. There is no account binding or new
identifying data, client data, external transfer, or tracking.
