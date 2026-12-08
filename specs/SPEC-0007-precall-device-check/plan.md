---
id: SPEC-0007
---

## Approach

Show the preparation screen from the existing call routes in `frontend/call.js`. Use the
browser's `getUserMedia` with one constraint per check and stop the returned tracks before
showing success. The Join button requests the existing token and mounts the call screen
after LiveKit connects.

## Alternatives rejected

Checking inside the LiveKit room can publish media. Keeping a local preview would hold the
device open and require additional cleanup.

## Risks

The browser can leave a permission request pending indefinitely. Keep Join and Back available,
release any track returned after leaving, and ignore results from a cancelled call attempt.
