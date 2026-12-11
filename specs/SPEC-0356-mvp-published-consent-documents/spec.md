---
id: SPEC-0356
title: Show the exact version of published consent documents
status: draft
goal: 1
data: none
---

# Show the exact version of published consent documents

MVP capability 23 lets people read the current terms and privacy policy before
signing in or accepting a change. The server publishes the text and version
together so browsers can display the document they submit for acceptance.

## Acceptance criteria

- Sign-in, re-consent, and account settings display the current published
  document text and its version. Draft copy remains labeled as such.
- When a newer version is published during sign-in or re-consent, the old
  version is rejected. The browser replaces the displayed documents and
  requires a fresh acceptance. The sign-in code can still be used while valid.
- If document loading fails, sign-in or re-consent can retry before requesting
  acceptance. Confirmation of an optional consent uses the displayed version.
- The signed-out document route returns only public text and versions. Consent
  decisions and acceptance history remain authenticated.

## Data

- **Stored:** No new records or fields. The existing consent history records
  the version accepted and when it was given or withdrawn.
- **Access:** The document text, names and versions are public. The history
  remains available to the signed-in owner.
- **Consent:** Required and optional documents keep their existing separate
  acceptance and withdrawal flows.
- **Sent outside:** None.
