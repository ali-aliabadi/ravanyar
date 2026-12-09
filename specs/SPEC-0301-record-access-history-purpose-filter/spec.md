---
id: SPEC-0301
title: Filter the private therapist access history by purpose
status: draft
goal: 1
data: clinical
---

# Filter the private therapist access history by purpose

Supports the client's access history in MVP capability 3. A client can
look for particular records such as an exercise or a shared journal entry
without paging through unrelated reads.

## Acceptance criteria

- The client can filter the existing history by a visible access purpose.
  The filter applies before pagination and can be cleared.
- The existing client scope continues to show only successful therapist reads
  of that client's records, using the ordinary date, reason and display name.
- The selection stays in the request body and the access panel clears it
  when closed.

## Data

- **Stored:** No new data is recorded.
- **Encrypted:** Existing clinical records keep their current encryption. Browsing reads only access metadata.
- **Consent:** The client chooses what to filter in their own history.
- **Retention:** Existing policy applies to history. The filter lasts until closing the panel.
- **Access:** The same client-only, no-store access history rules apply.
- **Sent outside:** Nothing.
