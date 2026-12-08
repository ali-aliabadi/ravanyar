---
id: SPEC-0089
title: Keep a trusted contact number in the client's private account
status: draft
goal: 2
data: identifying
---

A client can save one number they have permission to keep and open it from the urgent-help
card. Selecting the call link opens their device's phone app. The public emergency help
card still opens without requesting account data.

## Acceptance criteria

- [ ] A signed-in client can save, replace and remove a dialable number.
- [ ] Persian and Arabic-Indic digits are normalized for the dial link.
- [ ] Only the client can read the saved number. It is encrypted in the database and removed on account erasure.
- [ ] The app never sends the number to a provider or contacts anyone automatically.
- [ ] The private link is hidden before sign-in and the legacy public help card remains available.

## Data

- **Stored:** One optional phone number encrypted on the client's account. No name or notes.
- **Encrypted:** Under the client's key, authenticated to the account and field. There is no blind index because the number is never searched.
- **Consent:** The client provides the number and explicitly chooses to save it. A separate click opens the phone app. The form asks the client to save only a number they have permission to keep.
- **Retention:** Until replaced, removed, or erased with the account.
- **Access:** Only the account holder. A read audit records the role and opaque account ID without the number.
- **Sent outside:** The server sends it to the account holder only. The user's device handles any call they choose to place.
