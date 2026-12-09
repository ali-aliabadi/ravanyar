---
id: SPEC-0306
title: Show current and other valid account sign-ins
status: draft
goal: 1
data: identifying
---

# Show current and other valid account sign-ins

Supports the account protections in MVP capability 23. A signed-in person can
open a list of their valid sign-ins before using the existing revocation action.

## Acceptance criteria

- The account page shows the current sign-in first and paginates other valid
  sign-ins. It shows the time of sign-in and the expiry time.
- Rows omit device fingerprints, token hashes and database identifiers. The
  revocation action reloads an open list.
- Closing the list, leaving the account tab or signing out clears the displayed
  session history.

## Data

- **Stored:** Existing authentication session records provide the source.
- **Encrypted:** No credentials are read into the response. The existing token hash remains private.
- **Consent:** The signed-in person explicitly opens their own list.
- **Retention:** Existing expiry and revocation apply. The displayed list clears on navigation.
- **Access:** The current account only. Responses are non-cacheable.
- **Sent outside:** Nothing.
