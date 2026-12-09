---
id: SPEC-0196
title: Prepare a private text note from a voice journal entry
status: draft
goal: 2
data: clinical
---

# Prepare a private text note from a voice journal entry

Supports capability 16. The client can reuse their own text accompanying a
voice recording to draft a text-only summary. They can edit that summary before
saving it as an independent private note.

## Acceptance criteria

- When the voice entry's text is nonempty, the client can copy it into the
  current journal composer. An existing draft is preserved.
- Copying stays in the current page and sends no request. A new note is created
  only when the client presses the existing save button.
- The new text note follows the existing consented sharing flow if the client
  chooses a therapist later. The recording stays inside the original entry.

## Data

- **Stored:** Only the text note the client explicitly saves using the existing API.
- **Encrypted:** Both notes use the existing owner key and row location.
- **Access:** Both stay private until the client separately shares the text note.
- **Consent:** Preparing or saving the summary creates no sharing consent.
- **Retention:** The summary and original follow independent journal erasure.
- **Sent outside:** None.
