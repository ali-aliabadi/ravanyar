---
id: SPEC-0050
---

Issue a random code on demand for an active workshop registration. Use event-scoped keyed
lookup to confirm the code without decrypting anyone else's data. Reuse the workshop row
lock so withdrawal, check-in and seat changes do not conflict. Show check-in controls only
while the event is running.
