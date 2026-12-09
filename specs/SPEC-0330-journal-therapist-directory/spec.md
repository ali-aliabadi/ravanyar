---
id: SPEC-0330
title: Open the therapist directory from the private journal
status: draft
goal: 2
data: none
---

# Open the therapist directory from the private journal

Clients can choose to look for a therapist while using their journal. This
supports the human care path in MVP capability 16.

## Acceptance criteria

- An explicit action in the journal opens the ordinary therapist directory.
- The action works without a saved entry and passes no note, mood, category, or recommendation to the directory.
- Journal sharing still requires a separate, explicit action. Urgent help remains accessible from the application bar.

## Data

- **Stored:** Nothing new.
- **Encrypted:** The link neither reads nor writes private journal data.
- **Consent:** The client chooses to open the directory. Existing share consent is unchanged.
- **Retention:** Nothing new.
- **Access:** The existing signed-in journal and directory scopes are unchanged.
- **Sent outside:** Nothing.
