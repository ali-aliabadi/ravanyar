---
id: SPEC-0012
---

| Task | Acceptance check |
|---|---|
| Assign an exercise on a finished appointment | `test_therapist_assigns_and_client_tracks_exercise`, `test_exercises_reject_future_cancelled_and_unrelated_appointments` |
| Keep the exercise within the booked pair | Integration tests check encryption, cache headers, role checks and deletion. |
| Link therapist assignment to the client planner | In Firefox, select an invented session and assign an exercise. Switch to an invented client account and verify the completion control. |
