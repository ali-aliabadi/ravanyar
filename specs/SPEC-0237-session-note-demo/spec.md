---
id: SPEC-0237
title: Demonstrate the session draft review with a synthetic note
status: draft
goal: 1
data: clinical
---

An approved treating therapist can generate an explicitly labeled
sample draft for an ended session between two allowlisted accounts in
pre-launch. The draft is composed from a fixed fictional example.

## Acceptance criteria

- [ ] The sample is available only to the approved treating therapist
  for an ended booking between two allowlisted pre-launch accounts.
- [ ] The sample uses no media, conversation data, or AI provider.
- [ ] The therapist can edit, discard, or confirm the sample using the
  normal review path. The client's record shows only a confirmed sample.
- [ ] A sample does not overwrite an existing note, and it cannot be
  used to share a clinical referral.
- [ ] The client and clinician both see the sample label.

## Data

- **Stored:** A staged sample flag and fixed fictional summary and transcript in an existing session note row.
- **Encrypted:** Summary and transcript use the client's established note encryption.
- **Access:** The normal audited note scope. The client can read only confirmed material.
- **Consent:** The clinician explicitly creates and confirms the sample. There is no recording or external processing.
- **Sent outside:** None.
- **Retention:** The existing draft deletion, expiry and account deletion rules apply.
