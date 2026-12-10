# Plan

Keep one revocable, scoped calendar credential per client, indexed by a keyed hash.
Serve an authenticated iCalendar feed using the existing planner and exercise dates
and calendar serializer. Let the client manage the subscription from the planner.
