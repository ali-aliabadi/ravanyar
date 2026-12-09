---
id: SPEC-0201
title: Record professional credential review for service listings
status: draft
goal: 4
data: identifying
---

# Record professional credential review for service listings

Supports capabilities 7 and 22 and the shared verification requirement. An
administrator can record that they checked a service provider's credentials
against the relevant public professional register.

## Acceptance criteria

- The professional credential check is separate from reviewing listing text,
  sponsored placement and publishing the listing.
- The administrator confirms the check against the current listing revision.
  Editing the listing clears the check. An administrator can also remove it.
- Published service cards show when the check was recorded. Only the date
  appears publicly. Existing product cards and listing review stamps work as before.

## Data

- **Stored:** Review timestamp and account ID of the administrator.
- **Encrypted:** No private provider documents or licence numbers are collected.
- **Access:** Administrators record or remove a check. Published listings can show
  the date. The reviewer's account ID is internal.
- **Consent:** The check uses the provider's public professional listing.
- **Retention:** A changed listing or administrator removal clears the mark.
- **Sent outside:** Nothing. The administrator reviews the register separately.
