---
id: SPEC-0241
title: Watermark authorized worksheet downloads with a private copy code
status: draft
goal: 4
data: identifying
---

Each authorized worksheet attachment carries a private copy code. The
download panel tells learners the file includes this code.

## Acceptance criteria

- [ ] A download includes the original text and a distinct copy code.
- [ ] The same entitlement and edition get a stable code. A different
  entitled account or edition gets a different code.
- [ ] The code contains no direct account or purchase identifiers.
- [ ] Existing access rules still apply. On-screen text is unchanged.

## Data

- **Stored:** No new fields. Derive the private copy code from the entitled account, resource and edition on request.
- **Encrypted:** A purpose-specific keyed hash produces the code without placing account or receipt IDs in the attachment.
- **Consent:** The worksheet panel explains that the optional download includes a private copy code.
- **Retention:** The server does not retain generated codes. The learner keeps or deletes their own downloaded file.
- **Access:** Only the same authorized learner who can download the worksheet can request its code.
- **Sent outside:** No third-party transfer. The authorized learner receives the attachment over the existing HTTPS session.
