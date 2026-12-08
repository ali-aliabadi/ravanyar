---
id: SPEC-0026
---

Add a private sealed record profile to the account, with its own access purpose and no
relationship-wide grant. Fetch it only when the client opens it in the record and clear the
unencrypted view when they close it or navigate away.
