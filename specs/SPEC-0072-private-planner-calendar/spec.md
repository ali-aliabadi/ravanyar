---
id: SPEC-0072
title: Download a private calendar reminder for a personal task
status: draft
goal: 2
data: clinical
---

A client can download a calendar reminder for an unfinished task with a due date. They
choose the time in Tehran and when their calendar should alert them. The file uses a
generic title so the user's task text stays inside the planner.

## Acceptance criteria

- [ ] The client can choose a time and alert offset for their own dated unfinished task.
- [ ] The exported calendar event exposes only an opaque identifier, the time and a generic label.
- [ ] The server declines requests for another account's task, an undated task or an elapsed reminder time.
- [ ] The app neither schedules messages nor sends information to a calendar provider.

## Data

- **Stored:** No new persistence. Reading the existing encrypted task uses the planner grant.
- **Encrypted:** Task text and the saved due date remain encrypted under the client's key. The export contains generic text and the requested time over HTTPS with no-store.
- **Consent:** The client chooses to export each reminder and whether to import it into a calendar.
- **Retention:** The server retains no export file. The client controls any imported reminder.
- **Access:** Only the owner can generate the calendar file.
- **Sent outside:** Nothing from the app.
