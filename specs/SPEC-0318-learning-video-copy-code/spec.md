---
id: SPEC-0318
title: Show a private copy code on a protected lesson video
status: draft
goal: 4
data: identifying
---

# Show a private copy code on a protected lesson video

The in-app learning video player attaches an opaque copy identifier to an
entitled viewer. This serves copy identification in capability 8.

## Acceptance criteria

- An entitled viewer sees a stable code above the inline video on repeat views
  of the same edition. A different learner receives a different code.
- The code does not contain a learner name, contact detail or raw account ID.
- Unauthorized viewers and editorial previews do not receive a learner code.
- The inline marker clears when playback closes. The underlying media and
  external copies are outside the scope of this inline marker.

## Data

- **Stored:** No new state. The code is derived from an account, entitlement reference and edition.
- **Encrypted:** The application uses a keyed hash so the code does not expose its inputs.
- **Consent:** The viewer chooses to open the protected video in the app.
- **Retention:** The response is uncached and the code leaves the page with the player.
- **Access:** Only a viewer with a valid entitlement receives their code.
- **Sent outside:** Nothing.
