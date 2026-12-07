---
id: SPEC-0016
---

## Approach

Keep a per-booking consent ledger keyed by participant. Reuse the existing booking participant
check and current AI consent version. Check authorization before every Gemini request and
retry, and retain the existing therapist confirmation boundary.

## Risks

Withdrawal may coincide with a Gemini request. An already-started request can finish. Recheck
before retrying, discard the result after withdrawal, and prevent a withdrawn booking from
creating a new draft.
