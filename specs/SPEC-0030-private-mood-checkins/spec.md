---
id: SPEC-0030
title: Track private daily mood entries in the journal
status: draft
goal: 2
data: clinical
---

A client can choose a mood label for today and browse their check-ins in 14-day Tehran
periods. They can change today's label or remove a recorded day. The labels are personal
reflections and the history shows what the client selected.

## Acceptance criteria

- [ ] One account can save and replace one selection per Tehran day.
- [ ] The client can see and remove their selections from the recent history.
- [ ] Therapist, administrator and other client accounts cannot read the selections.
- [ ] Journal and referral sharing flows expose none of this feature's data.

## Data

- **Stored:** Account and entry IDs, creation time, a keyed date index and the encrypted mood label.
- **Encrypted:** The mood is sealed under the client's key with the entry ID as field binding.
  Date lookups use a keyed hash scoped to the account.
- **Consent:** The client explicitly chooses to save the label. Entries stay private.
- **Retention:** Clients can delete recorded days. Deleting the account removes all its rows
  and shreds the key.
- **Access:** Owner only, with non-cacheable responses and an audited read when the history
  includes a saved label.
- **Sent outside:** No provider receives selections or calculations.
