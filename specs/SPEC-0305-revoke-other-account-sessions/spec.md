---
id: SPEC-0305
title: Revoke other sign-ins from the account page
status: draft
goal: 1
data: identifying
---

# Revoke other sign-ins from the account page

Supports safe account access in MVP capability 23. A signed-in person can
end their other app sign-ins after using a shared browser.

## Acceptance criteria

- The account page asks for confirmation and applies the operation to the
  requesting account's other active bearer sessions.
- The current bearer and other accounts keep their access. Repeated
  confirmations produce the same session state.
- Revoked sessions receive the ordinary sign-in requirement on their next
  authenticated request. An already revoked request cannot revoke the survivor.

## Data

- **Stored:** Existing revocation timestamps on matching authentication sessions.
- **Encrypted:** Session secrets continue to be represented only by their token hashes.
- **Consent:** The signed-in owner confirms the action explicitly.
- **Retention:** Existing session expiry and retention apply.
- **Access:** The current authenticated account can revoke its own other sessions.
- **Sent outside:** Nothing.
