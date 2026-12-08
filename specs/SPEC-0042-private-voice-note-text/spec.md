---
id: SPEC-0042
title: Save private text alongside a voice journal entry
status: draft
goal: 2
data: clinical
---

The client can listen to a saved recording and type, edit or clear accompanying notes or a
transcript. The text stays attached to that private recording.

## Acceptance criteria

- [ ] The client can add, update and clear the text for their own voice entry.
- [ ] Existing text entries retain their existing behavior and cannot be changed by the voice-text control.
- [ ] The text is encrypted with the owner’s journal key, and its reads remain audited.
- [ ] Editing works for existing recordings when uploads are disabled, and no outside service receives audio or text.

## Data

- **Stored:** The voice entry keeps the optional text in its existing encrypted body field.
- **Encrypted:** The body uses the client key and binds the ciphertext to the specific entry.
- **Consent:** The client chooses to enter and save the text. Audio entries and their text stay private.
- **Retention:** Clearing replaces the body with an encrypted empty value. Deleting the entry or account removes the whole entry.
- **Access:** Client owner only. The existing journal read log covers both audio and text.
- **Sent outside:** No accompanying text or recording is transmitted.
