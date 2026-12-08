---
id: SPEC-0091
title: Record the instrument version on a confirmed assessment
status: draft
goal: 3
data: clinical
---

When recording a confirmed assessment, the treating clinician can include the edition
or version of the instrument actually used. The client sees it with the confirmed result.

## Acceptance criteria

- [ ] The authorised clinician can save, update or clear a version on their result.
- [ ] The client sees the recorded version along with the original instrument and date.
- [ ] Older results with no edition continue to open and can be corrected.
- [ ] The version remains encrypted and uses the same private access and audit rules as the result.
- [ ] Recording a version does not score, interpret or administer an assessment.

## Data

- **Stored:** Optional instrument version in the existing encrypted assessment result.
- **Encrypted:** The version uses the client's data key and the existing assessment row as associated data.
- **Consent:** The clinician expressly confirms the result for the existing appointment record.
- **Retention:** Until the result is removed or either participant's account is erased.
- **Access:** The client and the assigned clinician through the current assessment permissions and access audit.
- **Sent outside:** Nothing.
