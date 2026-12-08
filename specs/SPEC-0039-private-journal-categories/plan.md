---
id: SPEC-0039
---

Keep both category fields nullable for existing entries. Use a typed set of categories,
entry-bound encryption and an account-scoped blind index, paralleling the personal planner's
lookups. The filtered list uses an authenticated POST body to stay out of URL logs. Reuse
journal edit, cover and pagination behavior.
