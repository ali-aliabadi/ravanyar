---
id: SPEC-0093
title: Receive a written specialist opinion with separate consent
status: draft
goal: 3
data: clinical
---

The client can separately allow the selected specialist to send a written response to
an accepted non-urgent second-opinion request. The response is visible to the client
through that request during the active sharing window.

## Acceptance criteria

- [ ] A prior consent to share a question and summary does not permit publishing a response.
- [ ] A current, versioned written-response consent permits only the selected specialist to publish one response after acceptance.
- [ ] Only the client can open the response. The recipient can see that it was sent, and the original therapist has no response access.
- [ ] Revoking response consent clears the response without revoking the existing question sharing. Closing the referral clears both uses.
- [ ] Responding to a routine referral or a closed, expired or declined request is unavailable.

## Data

- **Stored:** Version and timestamp for explicit response consent, the recipient's publication timestamp, and one encrypted response.
- **Encrypted:** The response uses the client's data key and referral UUID as associated data with a separate field binding.
- **Consent:** The client explicitly authorises a written response from the named recipient. The author explicitly publishes it to the client. No onward sharing is inferred.
- **Retention:** At most the active referral window, with deletion on response-consent withdrawal, referral closure, decline, expiration or participant account erasure.
- **Access:** The client opens the response. The selected author can view delivery state and publish under active consent. Opening the response is audited.
- **Sent outside:** Nothing.
