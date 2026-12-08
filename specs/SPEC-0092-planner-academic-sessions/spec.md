---
id: SPEC-0092
title: Show confirmed academic sessions in the learner's private planner
status: draft
goal: 2
data: identifying
---

The learner's weekly planner shows confirmed academic meeting times alongside session
appointments and exercises. An agenda item leads back to the private academic requests.

## Acceptance criteria

- [ ] Only the requesting learner's active confirmations in the chosen Tehran week appear.
- [ ] Proposals without confirmation and withdrawn or cancelled times do not appear.
- [ ] Entries expose only the start time and a generic label.
- [ ] The existing planner remains usable for accounts without academic sessions.

## Data

- **Stored:** Nothing new. Reads the existing confirmation time through the learner's account.
- **Encrypted:** No clinical content or identifying text is added to the agenda.
- **Consent:** The learner chooses the academic request and confirms the proposed time.
- **Retention:** Follows cancellation, withdrawal and erasure of the existing academic request.
- **Access:** The requesting learner in their authenticated planner only.
- **Sent outside:** Nothing.
