---
id: SPEC-0261
title: Record marketplace sale permission separately from quality review
status: draft
goal: 4
data: none
---

Marketplace editors can record the public source and basis of a
product's sale permission. Sales permission is a separate record from
sponsorship and quality review.

## Acceptance criteria

- [ ] An administrator can record or clear sale-permission evidence
  for the current product and seller binding.
- [ ] Permission requires a public HTTPS link and a fixed basis choice.
  The server does not fetch the link.
- [ ] Changing the product details or assigned seller requires a fresh
  review of the permission. Existing quality reviews keep their rules.
- [ ] The admin listing shows the permission status independently.
