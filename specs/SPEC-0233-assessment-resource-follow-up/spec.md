---
id: SPEC-0233
title: Recommend a published learning resource with an assessment result
status: draft
goal: 3
data: clinical
---

An approved treating therapist can select one published educational
resource when confirming their recorded assessment result.

## Acceptance criteria

- [ ] The therapist can attach, change or remove a resource from the
  existing published catalog.
- [ ] Only the client and treating therapist see the link with the result.
  A withdrawn resource disappears from both views.
- [ ] Older clients can save text results without changing the resource.
- [ ] The recommendation is selected by the therapist and no assessment
  details are sent to the publisher.

## Data

- **Stored:** An optional published resource identifier inside the confirmed assessment's existing encrypted payload.
- **Encrypted:** The assessment and recommendation share the client's existing encryption key and row-specific associated data.
- **Access:** The existing audited assessment scope for the client and treating therapist.
- **Consent:** The therapist chooses the educational reference and confirms the result. The client chooses whether to open the publisher page.
- **Sent outside:** The publisher receives a normal page visit without the assessment, account identifier or referring URL.
- **Retention:** Removing the assessment or deleting the account removes its resource association.
