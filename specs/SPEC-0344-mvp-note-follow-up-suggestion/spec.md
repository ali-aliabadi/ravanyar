---
id: SPEC-0344
title: Show a therapist-only follow-up suggestion in the session draft
status: draft
goal: 1
data: clinical
---

# Show a therapist-only follow-up suggestion in the session draft

The session assistant can point to an existing therapist utterance about
the next session. The clinician can copy it into the optional follow-up
field, edit it or leave it out. This serves MVP capability 1.

## Acceptance criteria

- A suggestion is accepted only when the returned text exactly matches a therapist-labelled transcript line and fits in the follow-up field.
- Only the attending therapist can read the draft suggestion. It never pre-fills the editor, and the copy control cannot overwrite the therapist's text.
- Confirmation stores only the clinician's submitted follow-up and erases the suggestion with the transcript. Discard, expiry and consent withdrawal remove it with the rest of the draft.
- The invented sample demonstrates the same review controls without invoking a provider. Existing notes continue to work.

## Data

- **Stored:** An optional encrypted quotation on the unconfirmed note.
- **Encrypted:** Sealed with the client's existing record key and suggestion-specific associated data.
- **Consent:** Add no provider access. The existing consented, pre-launch, allowlisted summary request can return a quotation from the transcript it already receives.
- **Retention:** Erased on confirmation or discard. Existing unconfirmed-note expiry and consent withdrawal also erase the suggestion.
- **Access:** The attending therapist reads unconfirmed content through the same audited note endpoint. The client sees only the submitted follow-up after approval.
- **Sent outside:** No additional calls, clinical fields or recipients. The existing summary request asks for a structured response.
