---
id: SPEC-0327
title: Offer an optional in-app workshop reminder
status: draft
goal: 2
data: identifying
---

# Offer an optional in-app workshop reminder

Clients can turn on a private reminder for a booked workshop while using
Ravanyar. This supports workshop reminders in capabilities 9 and 11.

## Acceptance criteria

- Clients can enable and disable reminders from their workshop registrations. The setting starts off and stays in memory for the current page.
- A reminder appears in the final 30 minutes before the next reserved, published workshop. Cancelled, withdrawn and already started workshops are excluded.
- The reminder uses generic text and offers a route to the reservation list. It clears at the start, on sign-out and on private checkout or live-room routes.

## Data

- **Stored:** Nothing new. The read checks existing registration and publication state.
- **Encrypted:** No encrypted registration field is read or returned. The response contains only an optional start time.
- **Consent:** A signed-in client explicitly opts in. There are no system notifications.
- **Retention:** The response is not cacheable, and the setting clears on sign-out or reload.
- **Access:** Only clients with consented sessions can request their own upcoming workshop time.
- **Sent outside:** Nothing.
