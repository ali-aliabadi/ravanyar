---
id: SPEC-0011
title: Show confirmed session summaries in the client's record
status: draft
goal: 1
data: clinical
---

## Problem

Clients can open a confirmed summary from an appointment, but need to look through booking
history to find the summaries they want to revisit.

## Outcome

The client has a record tab that lists therapist-confirmed summaries by session date. The user
can open a summary from that list. Sessions without a confirmed summary are excluded.

## Scope

Display the summaries already available to the client under SPEC-0005. Preserve access from
booking history. This does not add a new clinical entry type, record sharing or assessment data.

## Acceptance criteria

- [ ] The client sees only sessions with confirmed summaries and can open a summary in the record.
- [ ] The record shows an empty state when no summaries are available.
- [ ] Summary responses use `Cache-Control: no-store`; existing authorization and access logs apply.

## Data

- **Stored:** No additional records. Existing confirmed summaries and appointment metadata are read.
- **Encrypted:** Summaries remain encrypted under the client's key as specified in SPEC-0005.
- **Consent:** Existing session-summary consent and therapist confirmation apply. No new use or sharing.
- **Retention:** Existing summary retention and account-deletion rules apply. The view clears when left.
- **Access:** The signed-in client opens only their confirmed summaries. Existing log entries record each read.
- **Sent outside:** Nothing new. The record view uses only Ravanyar APIs.
