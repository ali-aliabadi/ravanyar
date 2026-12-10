---
id: SPEC-0345
title: Include today's therapist assignments in the private planner reminder
status: draft
goal: 2
data: clinical
---

# Include today's therapist assignments in the private planner reminder

Clients can find and finish therapist-assigned exercises due today in the
planner. The in-app reminder can include these assignments after the client
enables it. This supports MVP capability 11.

## Acceptance criteria

- The Today view shows the client's assigned exercises due on the current Tehran date and lets them toggle completion.
- The opt-in reminder reports whether a personal task or an assigned exercise is due today and unfinished. It continues to expose only one Boolean and shows a generic message.
- The choice applies to the current page until reload or sign-out. Callers that omit the exercise opt-in continue to get the personal task status.
- The reminder link opens Today. Overdue and weekly views preserve their existing behavior.

## Data

- **Stored:** Nothing new. Exercise completion uses the existing assignment record. Reminder preference stays in the open page.
- **Encrypted:** The existing encrypted exercise payload and personal task storage apply. There is no date or title exposed in the reminder response.
- **Consent:** The client explicitly enables the in-app reminder that covers tasks and exercises.
- **Retention:** Existing exercise and audit retention apply. Preferences reset on reload or sign-out.
- **Access:** The reminder and exercise dates are scoped to the authenticated client. Reads use the existing audit paths.
- **Sent outside:** Nothing. The reminder only appears inside the app.
