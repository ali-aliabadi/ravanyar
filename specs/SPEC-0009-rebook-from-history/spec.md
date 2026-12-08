---
id: SPEC-0009
title: Rebook a therapist from appointment history
status: draft
goal: 1
data: none
---

## Problem

Clients who want to see the same therapist again have to find them in the directory.

## Outcome

A past booked session links directly to the therapist's profile and available times. Booking
again follows the existing confirmation flow and leaves the previous session intact.

## Acceptance criteria

- [ ] A past booked session with a therapist name shows the rebooking link alongside its
  existing status or summary.
- [ ] Upcoming, cancelled, and moved sessions and rows with a cleared therapist name do not
  show the link.
- [ ] The link opens fresh availability without moving the old session or creating a booking.
