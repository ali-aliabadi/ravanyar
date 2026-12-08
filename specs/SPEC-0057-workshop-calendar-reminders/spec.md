---
id: SPEC-0057
title: Download a private calendar reminder for an upcoming workshop
status: draft
goal: 4
data: identifying
---

A registered client can download an upcoming workshop's start and end times as an
iCalendar event with a 30-minute reminder. The file uses a generic title and no joining link.

## Acceptance criteria

- [ ] Only the owner of an active, upcoming registration can download a calendar event.
- [ ] The event includes generic text, a private flag, a stable calendar ID and UTC times.
- [ ] It omits workshop titles, locations, names, instructions and session links.
- [ ] The client controls whether the file goes into a calendar and how its reminder is used.

## Data

- **Stored:** No new persistence. The calendar file uses the existing opaque registration UUID and workshop times.
- **Encrypted:** No new sensitive data is stored. The file contains generic text and uses HTTPS with no-store.
- **Consent:** The requester chooses to download the calendar file and can delete it from their calendar.
- **Retention:** The app does not retain a copy. The client controls the exported file.
- **Access:** Only the owner of an active registration can download it through the authenticated endpoint.
- **Sent outside:** The app sends nothing to a calendar provider.
