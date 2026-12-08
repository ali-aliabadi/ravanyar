---
id: SPEC-0175
title: Document each payment flow with its own OpenAPI schemas
status: draft
goal: 1
data: none
---

# Document each payment flow with its own OpenAPI schemas

Supports capability 2. The shared OpenAPI document needs distinct schemas for
appointment, learning pack, workshop and marketplace payments.

- Appointment checkout advertises its slot and confirmed price, while learning pack
  checkout advertises its pack and edition.
- Each receipt and reconciliation endpoint refers to its own payment schema.
- The request and response fields, permissions, and verification logic stay as defined
  by the existing endpoints.
