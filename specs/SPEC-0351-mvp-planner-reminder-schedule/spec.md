---
id: SPEC-0351
title: Save a private daily planner reminder time
status: draft
goal: 2
data: clinical
---

# Save a private daily planner reminder time

Clients can opt in to an in-app reminder by choosing a daily Tehran time. This
extends the page-only reminder in SPEC-0264 and SPEC-0345 for MVP capability 11.

## Acceptance criteria

- The reminder starts disabled. The client can set or change the time, or turn it off, from the planner. The preference persists across sessions.
- After the chosen time, a visible ordinary client screen can show one generic notice if an unfinished task or assigned exercise is due that Tehran day. The existing screen exclusions apply.
- Dismissing today's reminder suppresses it across sessions for that Tehran date. The next date can show a new reminder.
- Legacy queries for the due status still work. The reminder sends no operating system notification or message.

## Data

- **Stored:** The enabled time and, if dismissed, the last dismissal date on the account.
- **Encrypted:** Both values are stored together under the owner's data key with the account field as associated data.
- **Access:** The signed-in owner can change or retrieve the preference. Reads are audited through the existing planner access path. The notice shows no title, count or clinical details.
- **Consent:** The client opts in by saving a time and may turn off the reminder in the planner.
- **Retention:** Disabling the reminder or erasing the account removes the preference. A new dismissal replaces the previous date.
- **Sent outside:** Nothing. The notice appears only inside the signed-in app.
