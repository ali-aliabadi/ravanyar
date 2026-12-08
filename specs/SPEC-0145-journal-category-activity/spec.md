---
id: SPEC-0145
title: Private journal category activity
status: draft
goal: 2
data: clinical
---

# Private journal category activity

Source: capability 16, Emotional Journal.

## Requirements

- On demand, show the client four consecutive seven-day windows covering today
  and the previous 27 days in Tehran time.
- Show counts by the category the client selected and a count of uncategorized
  entries. Reflect category changes and deletion on refresh.
- Count every saved text or voice entry once. Keep the journal body, audio,
  IDs, and per-entry times outside the response. Provide empty-period states.
- The summary describes the client's own tagging activity and does not infer
  their mood, health, or treatment progress.

## Data

- **Stored:** no new permanent data. The summary uses existing owner-bound
  category indexes and entry creation times.
- **Encrypted:** the journal already stores body, audio and category under the
  client's key. Counts use category blind indexes and never decrypt content.
- **Access:** the active client who owns the journal. Therapists and
  administrators have no route to the summary.
- **Consent:** the owner opens the private summary. There is no additional
  permission to disclose the summary.
- **Retention:** no summary is saved. Only the existing access audit records
  that the client read their journal data, without holding count values.
- **Sent outside:** nothing. Only that active client receives the summary.
