---
id: SPEC-0215
title: Browse sponsored listings in a separate marketplace view
status: draft
goal: 4
data: none
---

# Browse sponsored listings in a separate marketplace view

Supports capability 6. Shoppers can browse paid placements separately and
limit them to a public product category they choose.

## Acceptance criteria

- The main marketplace uses the regular catalog. A labeled link opens the
  dedicated sponsored catalog and its entries carry their existing labels.
- Category filtering and pagination apply within the selected catalog.
  Both views show published entries only.
- The API continues to return the combined catalog when no filter is
  supplied. Sponsorship and editorial quality remain independent fields.
- Switching catalogs uses only the current public view and category.
  No profile, journal, clinical record or saved interests inform placement.
