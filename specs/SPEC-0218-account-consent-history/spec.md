---
id: SPEC-0218
title: Show accepted consent versions in the account
status: draft
goal: 1
data: identifying
---

# Show accepted consent versions in the account

Supports MVP capability 23. A signed-in person can review the document
versions they accepted and when they ended.

## Acceptance criteria

- Account settings show the document, accepted version, acceptance time, and
  end time when available, newest records first.
- The required-document indicator uses the accepted current version.
  Existing accept, reaccept and withdraw actions remain available.
- Only the signed-in account's history appears. A sign-out clears it, and the
  history response carries no-store.
- Historical dates use the recorded values. The history does not imply that
  a newer publication was accepted.

## Data

- **Stored:** No new records. Read the existing consent audit rows.
- **Encrypted:** The feature adds no data fields. Existing consent rows carry
  account references, document version identifiers and timestamps.
- **Access:** Only the authenticated account owner.
- **Consent:** Uses the existing accept and withdraw operations.
- **Sent outside:** Nothing.
- **Retention:** Existing consent and account retention apply.
