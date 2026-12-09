---
id: SPEC-0329
title: Show organizers a coarse anonymous workshop feedback result
status: draft
goal: 3
data: identifying
---

# Show organizers a coarse anonymous workshop feedback result

Attendees can separately answer whether a finished workshop was useful. The
organizer can later see a coarse result. This supports capability 9.

## Acceptance criteria

- A client with recorded attendance can explicitly submit one usefulness answer during the seven days after a published workshop ends.
- The organizer can see a coarse result after the window closes, and only when each answer group contains at least five responses.
- No individual answer, count, submission time, or attendee list is returned. The existing private workshop rating remains independent.
- Withdrawal and organizer account deletion clear the survey. Learner account deletion clears their deduplication receipt.

## Data

- **Stored:** Two counters in an encrypted workshop tally. A keyed, workshop-bound deduplication receipt records that the learner submitted and the disclosure version. It has no answer or submission time.
- **Encrypted:** The tally is bound to the workshop and field under the application's encryption key. The receipt uses a keyed hash.
- **Consent:** The learner sees the aggregate-only use and irreversibility before sending. Participation is optional.
- **Retention:** Withdrawal or organizer deletion erases the tally and all receipts. Learner deletion removes the receipt. Once counted, an answer cannot be traced and subtracted.
- **Access:** Only the eligible learner sees their submission flag. Only the approved organizer sees the final result band.
- **Sent outside:** Nothing.
