---
id: SPEC-0073
title: Record editorial review dates for Explore resources
status: draft
goal: 2
data: identifying
---

Administrators can review the metadata and source of a resource in Explore. Approved
entries display the internal review date separately from dates supplied by the publisher.

## Acceptance criteria

- [ ] The administrator can confirm and revoke a review for an existing catalog entry.
- [ ] A review applies to the exact title, description, source and other catalog metadata seen by the editor.
- [ ] Changing the catalog entry clears the displayed review date until it is reviewed again.
- [ ] Public views expose the review date without identifying the reviewer.
- [ ] The editor reviews source and catalog metadata. The label does not imply clinical endorsement.

## Data

- **Stored:** Resource ID, catalog fingerprint, review timestamp and opaque administrator UUID.
- **Encrypted:** No plaintext reviewer names, contact details or client information are stored.
- **Consent:** Administrators explicitly record a review. No client preference or interaction is recorded.
- **Retention:** The review persists until replaced or revoked. Account erasure clears the reviewer association.
- **Access:** Administrators manage reviews. Signed-in readers see the editorial date only.
- **Sent outside:** Nothing. Readers can optionally open the original source link.
