---
id: SPEC-0347
title: Choose a private category when saving a voice journal entry
status: draft
goal: 2
data: clinical
---

# Choose a private category when saving a voice journal entry

Clients can assign the same private categories to voice recordings as text
notes when they explicitly save. This supports MVP capability 16.

## Acceptance criteria

- The save-enabled preview offers an optional category. Choosing it never starts an upload. Discarding the recording clears the category.
- Saving validates and stores the clip and optional category in one operation. Omitted categories keep the existing behavior.
- Voice entries appear under the selected category in the owner's existing private journal filter and can still be relabelled.
- When uploads are disabled, the local preview and file download are still available without a category selector.

## Data

- **Stored:** Existing optional journal category and its keyed lookup index. No new fields.
- **Encrypted:** Audio and category are both sealed with the owner's current key and their distinct associated data.
- **Consent:** The owner explicitly saves the selected clip and optional category.
- **Retention:** Discard clears the local preview and selection. Existing entry deletion and retention apply.
- **Access:** The existing owner-scoped journal and audit paths apply. Voice entries remain private.
- **Sent outside:** Nothing beyond the existing authenticated journal upload.
