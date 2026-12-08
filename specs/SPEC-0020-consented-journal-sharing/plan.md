---
id: SPEC-0020
---

Reuse the existing journal storage and completed-booking relationship. Store consent as a
separate receipt, with a unique active receipt per entry. Check the exact receipt in the access
service and lock it while reading so withdrawal and a concurrent read serialize. Fetch text on
demand, with a non-cacheable response. Keep owner and therapist views in their role-specific tabs.
