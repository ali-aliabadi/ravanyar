---
id: SPEC-0298
title: Clear directory search state when the session ends
status: draft
goal: 1
data: none
---

# Clear directory search state when the session ends

Supports the privacy requirements of MVP capabilities 2 and 23. A search term
or care specialty can reveal what the previous user was looking for on a shared device.

## Acceptance criteria

- The directory keeps submitted filters while the signed-in client opens a profile
  and returns to their results.
- Signing out clears the search text, specialty and availability filter. A new
  sign-in in the same tab starts with the default directory.
- The common local sign-out path handles both explicit and expired sessions.

## Data

No new data is stored. This clears the transient search form state on sign-out.
