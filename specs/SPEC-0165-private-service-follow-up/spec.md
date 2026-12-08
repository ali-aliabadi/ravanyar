---
id: SPEC-0165
title: Track private follow-up on saved services
status: draft
goal: 4
data: identifying
---

# Track private follow-up on saved services

Supports capabilities 7 and 22. An account owner can keep track of whether they
contacted a provider through its own public site or finished following up.

## Acceptance criteria

- The owner can set a saved, current listing to saved, contacted or follow-up complete.
- The view describes status as something the owner records themselves.
- A stale listing or missing entry cannot acquire a follow-up status. Re-saving a
  changed listing starts at saved. Re-saving the same listing keeps its current status.
- Existing saved entries start at saved. Removing an entry or deleting the account
  removes the status.

## Data

- **Stored:** One optional fixed status per saved service revision, with no free text
  or dates. No fields about any clinical care or reason for seeking a service.
- **Encrypted:** The status stays within the owner-encrypted shortlist.
- **Access:** Only the active account owner. Audit rows contain no listing or status.
- **Consent:** The owner changes or clears the status explicitly.
- **Retention:** Same as the shortlist entry.
- **Sent outside:** Nothing. No status sends a message or creates an appointment.
