---
id: SPEC-0312
title: Edit a private text journal entry
status: draft
goal: 2
data: clinical
---

# Edit a private text journal entry

Client owners can refine their private notes and manually written summaries in
MVP capability 16.

## Acceptance criteria

- The owner can edit the text without changing the entry date or category.
- An unexpired share blocks edits until the owner withdraws it or it expires.
- Editing and sharing require the revision the owner viewed. A stale screen
  cannot overwrite a newer edit or authorize disclosure of changed text.
- Existing unedited entries and audio notes keep their current behavior.

## Data

- **Stored:** The existing encrypted body is overwritten. A random revision identifies the current version.
- **Encrypted:** The body keeps its existing per-person key and row binding.
- **Consent:** Every share is deliberate and covers the exact current revision.
- **Retention:** The app keeps the current body and erases it through the existing deletion paths.
- **Access:** Only the owner can edit. The named therapist can read under a specific unexpired grant.
- **Sent outside:** Nothing.
