---
id: SPEC-0019
title: Assign an education resource from Explore
status: draft
goal: 2
data: clinical
---

## Problem

Therapists can assign exercises, but cannot select a sourced resource from Explore for a client.

## Outcome

An approved therapist can attach a resource from the catalog to an exercise for a finished
appointment, with optional written instructions. The client can open it and mark it complete in
the planner. Text-only exercises still work.

## Acceptance criteria

- [ ] Explore and the therapist's selection show resources from the same catalog.
- [ ] Only the approved therapist on a finished appointment can create the assignment.
- [ ] A client can see and update completion only for their own exercise.
- [ ] A resource uses its catalog URL. The therapist cannot submit a URL as a resource reference.
- [ ] The library's topic filtering does not save or send preferences, and publisher links
  omit the Ravanyar referrer.

## Data

- **Stored:** Resource ID alongside the existing instruction and completion flag in the exercise.
- **Encrypted:** The attachment ID is encrypted in the existing client payload with the entry's
  associated data. The separate catalog itself contains publisher metadata only.
- **Consent:** This is the existing exercise relationship. The client chooses whether to open
  a publisher link. Ravanyar sends no assignment details, record data, or referral to the publisher.
- **Retention:** Existing account deletion removes the exercise and its encrypted resource ID.
- **Access:** The client and the approved therapist on the appointment. Existing exercise reads
  are audited by actor and client IDs.
- **Sent outside:** No server request to a publisher. Browser navigation omits the referrer.
