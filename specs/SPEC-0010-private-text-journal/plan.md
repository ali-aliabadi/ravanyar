---
id: SPEC-0010
---

## Approach

Store one row per entry. Use `seal`, `authorize` and `unseal` under a journal-specific access purpose.
Page the owner's dates without reading every entry's text. Serialize entry creation against account
deletion using the existing account row. The frontend clears sensitive views when the client navigates away.

## Risks

Clinical text must never reach logs, error responses, third parties, or browser persistence. Verify
ciphertext, denied reads, response headers, and account deletion against Postgres.
