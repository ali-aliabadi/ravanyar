---
id: SPEC-0046
---

Use the existing review checkout state. Add one timestamp and administrator reference to record
acknowledgment. Review reads skip the encrypted payment fields, and an idempotent update sets
the reviewer only once. The receipt continues to show the verified sandbox transaction outcome.
