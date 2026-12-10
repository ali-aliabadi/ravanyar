---
id: SPEC-0349
title: Subscribe to private planner deadlines from a calendar app
status: draft
goal: 2
data: clinical
---

# Subscribe to private planner deadlines from a calendar app

Clients can opt in to a one-way iCalendar subscription for pending planner
deadlines. This implements the external calendar connection in capability 11.

## Acceptance criteria

- The planner explains which dates will be shared before a client enables access. It displays the calendar URL, username and dedicated password after the client consents. The password can be replaced, or the subscription turned off.
- Clients that support authenticated iCalendar can refresh the feed. It shows a generic all-day event for each Tehran date with a pending personal task or assigned exercise in the next 30 days. Changes to deadlines or completion are reflected on refresh.
- The response contains no titles entered by the client or therapist, account identifiers, clinical content, appointment times, or alerts. Requests require the separate calendar password in the Authorization header. An empty feed is valid.
- The dedicated password grants no account access. Revocation, rotation, account erasure, or withdrawal of the required consents stops future access with that password as applicable. Previously downloaded events are controlled by the external calendar.

## Data

- **Stored:** Owner ID, consent version and timestamp, and a blind index of one random calendar credential. Existing deadlines remain in their current encrypted rows.
- **Encrypted:** The password is shown once and never stored recoverably. Calendar dates are read with the owner's existing grants and access audit.
- **Access:** Clients manage only their own calendar. The calendar credential can only read this feed for its owner.
- **Consent:** A separate versioned confirmation authorizes this export. The signed-in owner can revoke access at any time.
- **Retention:** Revocation and erasure remove the credential. Rotation replaces it. The external calendar may keep data that it already downloaded.
- **Sent outside:** Only generic event labels and deadline dates, in response to authenticated requests from the calendar chosen by the client.
