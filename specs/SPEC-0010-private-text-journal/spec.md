---
id: SPEC-0010
title: Keep a private text journal between sessions
status: draft
goal: 2
data: clinical
---

## Problem

Clients have no private place in Ravanyar to write and revisit their own reflections between sessions.

## Outcome

Clients can write, read, and delete private text entries from a Persian journal tab. Opening a date
displays the entry only to its author. Dated entries remain available until the client deletes them.

## Scope

Text-only entries with a page of dates and a detail view. Journal entries never appear in the session
record or a therapist or administrator view. Voice, editing, analysis, referral and sharing are separate work.

## Acceptance criteria

- [ ] An authenticated client can create an entry, list their entries by date, read one, and delete it.
- [ ] A different client cannot discover, read, or delete an entry. Therapist and admin roles cannot use this feature.
- [ ] The database stores ciphertext and journal reads write access-log rows. Invalid input is not echoed.
- [ ] Journal responses are non-cacheable. Deleting the account removes all entries and shreds the key.

## Data

- **Stored:** Opaque entry and account IDs, creation time, encrypted first-person clinical text.
- **Encrypted:** The full text under the client's key with record-specific associated data. No text search or blind index.
- **Consent:** The client intentionally chooses to save an entry. Current terms and privacy are required for journal access. There is no permission to share, record, or use the text for another purpose.
- **Retention:** Until the client deletes the entry or the account. Account deletion removes the entries and shreds their key.
- **Access:** The author alone, with an access-log row per list or opened entry. The browser requests no persistent caching and clears the view on navigation.
- **Sent outside:** Nothing. Journal content is not sent to any model or service outside Ravanyar.
