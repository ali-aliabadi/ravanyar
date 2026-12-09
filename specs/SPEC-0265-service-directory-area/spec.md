---
id: SPEC-0265
title: Filter family and professional services by published service area
status: draft
goal: 4
data: none
---

# Filter family and professional services by published service area

Supports capabilities 7 and 22. A signed-in directory visitor can select a published service
area and combine it with the existing service type and contact mode filters.

## Acceptance criteria

- Options come from non-empty service areas on published provider listings only. Drafts,
  removed listings and products cannot add a selectable area.
- The area combines with the other filters before pagination. Clearing it restores listings
  without a specified area as well as those with one.
- The filter uses the area already shown on the provider listing. The app does not ask for
  the visitor's location or save or share their choice.

## Data

Only existing public service-area labels are queried. No new data is stored or sent outside Ravanyar.
