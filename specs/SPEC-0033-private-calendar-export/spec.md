---
id: SPEC-0033
title: Export an upcoming appointment as a private calendar file
status: draft
goal: 2
data: clinical
---

A client can download a generic appointment event for manual import into a calendar app.
The confirmation explains that the file contains the appointment time and will not update
automatically if the appointment is changed.

## Acceptance criteria

- [ ] The owner of a booked future session can download an iCalendar file with the correct start and end times.
- [ ] Cancelled, moved, and past appointments cannot be exported.
- [ ] The file has a generic title and contains no participant name, contact detail, notes or call link.
- [ ] The browser makes the download request only after the client confirms.

## Data

- **Stored:** No new persistent server data. The user can keep the file on their own device.
- **Encrypted:** Existing booking storage is unchanged. The user controls the downloaded file.
- **Consent:** An on-screen confirmation authorizes one local file download. There is no calendar account connection.
- **Retention:** The server generates the attachment on demand without saving a copy. The response prohibits caching.
- **Access:** Only the client booked for the appointment can download its time. Access is audited.
- **Sent outside:** No information is transmitted by Ravanyar to a calendar provider. A client can choose to import the downloaded file.
