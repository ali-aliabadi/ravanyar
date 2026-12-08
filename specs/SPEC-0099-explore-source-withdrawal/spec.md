---
id: SPEC-0099
title: Withdraw an Explore resource from publication
status: draft
goal: 2
data: clinical
---

An editor can immediately remove an unsuitable resource from Explore and from
exercise links. A separate confirmation restores the resource after the editor
reviews the current title and source. Previous exercises and reading history
stay intact.

## Acceptance criteria

- [ ] Only admins can withdraw and restore a resource.
- [ ] Explore and its source-linked answers omit the withdrawn resource.
- [ ] A therapist cannot assign a withdrawn resource. Existing exercises keep
  their original text, deadline and completion with the link hidden.
- [ ] A regular review or clearing a review cannot restore a withdrawn resource.
- [ ] Restoration requires reviewing the exact current catalog version.

## Data

- **Stored:** A withdrawal timestamp on the existing catalog review row. No change
  to stored exercise assignments or private progress.
- **Encrypted:** No new identifying or clinical data.
- **Consent:** An editor explicitly confirms the visibility change.
- **Retention:** The withdrawal lasts until an editor restores the current resource.
- **Access:** Editors see the withdrawal entry. The catalog omits the resource.
- **Sent outside:** Nothing.
