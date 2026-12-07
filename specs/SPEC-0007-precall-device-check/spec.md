---
id: SPEC-0007
title: Check devices before joining a session
status: draft
goal: 1
data: clinical
---

## Problem

Clients and therapists currently connect to the session before they find out whether the
browser can access their camera or microphone.

## Outcome

Both participants see a preparation screen before connecting. They can check camera and
microphone access separately or join without checking. A test gives local feedback and
releases the device as soon as the browser grants access.

## Scope

**In:** the preparation screen, optional browser device access checks, and a retry on failed
connection. Explicitly joining a session still uses the existing time and access checks.

**Out:** device selection, microphone levels, recorded playback, a shared waiting room, and
changes to call or session-assistant permissions.

## Acceptance criteria

- [ ] Opening the call screen shows the preparation screen and requests neither media nor a
  join token.
- [ ] Each check requests only the chosen kind of device. The UI reports success or failure
  and the browser stops the test stream immediately, even after navigation.
- [ ] Joining skips any checks, uses the existing token endpoint, and connects to the call.
- [ ] A failed connection leaves the join control available for retry.

## Data

- **Stored:** Nothing. Browser capture may briefly expose the participant's camera or microphone to the page.
- **Encrypted:** Nothing persists or travels over the network during a check.
- **Consent:** The participant chooses a device check and the browser controls permission. The test grants no recording or AI consent.
- **Retention:** All tracks stop immediately when access is granted. The page keeps only the displayed result until navigation.
- **Access:** The participant sees the result. It writes no access-log row.
- **Sent outside:** Nothing. Joining the real call remains governed by SPEC-0005.
