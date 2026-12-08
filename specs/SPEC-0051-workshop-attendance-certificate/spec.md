---
id: SPEC-0051
title: Print an attendance certificate after an attended workshop
status: draft
goal: 4
data: identifying
---

After a workshop ends, a client with a recorded check-in can open a Ravanyar attendance
certificate. The browser can print or save the certificate. The certificate describes the
recorded presence at that event.

## Acceptance criteria

- [ ] Only an attendee whose organizer recorded check-in can open a certificate after the event ends.
- [ ] The certificate shows the workshop title, date, recorded attendance and a reference ID.
- [ ] A participant can optionally add a display name in the browser. The name stays on their device.
- [ ] Printing shows only the certificate content. The download section does not reveal another attendee.

## Data

- **Stored:** No new persistent fields. The certificate derives from existing attendance records.
- **Encrypted:** The check-in code remains protected as before and is excluded from the certificate.
- **Consent:** The attendee chooses to open and print their record. Any optional display name is entered locally.
- **Retention:** The certificate is only available while the ownership and attendance record exists. The client controls any printed copies.
- **Access:** Client owner only. Certificate reads are recorded under the attendance access purpose.
- **Sent outside:** No data goes outside Ravanyar unless the client chooses where to print or share their copy.
