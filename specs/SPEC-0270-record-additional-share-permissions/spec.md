---
id: SPEC-0270
title: Include separate goals, opinion and session-rating permissions in the record
status: draft
goal: 1
data: clinical
---

# Include separate goals, opinion and session-rating permissions in the record

Supports MVP capability 3 and capability 18. The client can review active sharing of a care
goal snapshot, a written second opinion and a session rating alongside journal and referral
permissions. Separate rows distinguish the access granted to each professional.

## Acceptance criteria

- Each current consent shows the actual recipient, sharing date and expiry where applicable.
  Stored but private opinions, goals and ratings do not add a row.
- Existing independent withdrawal and expiry behaviour determines which rows are available.
  Editing a rating that withdraws the previous grant removes it from the list.
- The client follows the existing management link for the selected permission. The overview
  never loads goals, an opinion, a rating value or other clinical content.

## Data

- **Stored:** No new fields or records beyond the existing record-read access log.
- **Encrypted:** Existing encrypted payloads remain unopened in this metadata-only view.
- **Consent:** Every additional row requires its existing explicit share. No sharing is added
  or expanded by opening the list.
- **Retention:** Existing expiry, change, withdrawal and account erasure behaviour applies.
- **Access:** Only the owner can open the list. Recipient visibility retains the existing
  active-permission checks.
- **Sent outside:** Nothing.
