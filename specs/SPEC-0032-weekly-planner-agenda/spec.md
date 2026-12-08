---
id: SPEC-0032
title: Show appointments and exercise deadlines in the weekly planner
status: draft
goal: 2
data: clinical
---

The weekly personal planner shows the client’s appointments and dated exercises alongside
personal tasks. It displays Tehran times and lets the client navigate to the existing booking
and exercise screens to manage them.

## Acceptance criteria

- [ ] The selected seven Tehran days show only the client’s booked appointments and exercise deadlines.
- [ ] Cancelled and moved appointments and undated exercises stay out of the calendar.
- [ ] The calendar uses existing owner permissions and audits exercise reads.
- [ ] Existing task and exercise screens retain their editing and completion controls.

## Data

- **Stored:** No new persistent data. The view combines existing appointments and exercise deadlines.
- **Encrypted:** Exercise text, completion and due dates stay in the existing encrypted payload.
- **Consent:** Existing client access only. There is no new clinical data use or sharing.
- **Retention:** Existing booking and exercise retention rules apply.
- **Access:** Client owner only. Exercise reads use the existing access log.
- **Sent outside:** No agenda information goes to a third party.
