---
id: SPEC-0159
title: Suggest a discussion topic for an academic workshop
status: draft
goal: 3
data: identifying
---

# Suggest a discussion topic for an academic workshop

Sources: capabilities 10 and 24, Academic Hub and Educational Case Discussion.

## Requirements

- An enrolled client can propose one fixed educational topic to the organizer
  of a published workshop that links to a fictional case or research reading.
- The client sees and confirms a separate notice. They can replace the topic
  or withdraw it. The organizer sees only a topic chosen by at least five
  current attendees, without a count, identity, or individual submission.
- The aggregate is available before and during the workshop. Views use the
  current publication, organizer approval, enrollment and consent version.
- Cancelling a seat, withdrawing a workshop, and account erasure clear the
  applicable choices. The feature accepts preset topics only.

## Data

- **Stored:** a per-seat preset choice, keyed aggregate index and date and
  version of the separate disclosure consent.
- **Encrypted:** the choice is sealed under the attendee's data key, bound to
  the specific seat. A workshop-specific keyed index supports aggregation.
- **Access:** the client reads their own choice. The verified organizer sees
  only qualified preset topics and receives no identity or item-level record.
- **Consent:** the attendee explicitly agrees to the versioned overview, and
  they can withdraw. It is independent of roster names and attendance.
- **Retention:** the attendee can clear a choice from their reservation.
  Seat cancellation, workshop withdrawal and account erasure also clear it.
- **Sent outside:** none.
