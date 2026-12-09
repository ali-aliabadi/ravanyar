---
id: SPEC-0221
title: Find therapist-assigned education in Explore
status: draft
goal: 2
data: clinical
---

# Find therapist-assigned education in Explore

Supports MVP capability 4. A client can find published resources assigned
through their existing therapy exercises in a dedicated Explore view.

## Acceptance criteria

- The private view lists only the client's assignments that link to a
  currently published educational resource.
- The response includes public resource metadata, the assignment ID, and
  the client's completion state. Assignment instructions are omitted.
- The client can mark an assignment complete or undo it. The result appears
  through the existing exercise workflow and stays separate from general
  Explore reading progress.
- Other accounts cannot read or change those assignments. Withdrawn
  resources and text-only exercises stay out of the Explore view.

## Data

- **Stored:** Only the existing exercise completion field may change.
- **Encrypted:** Assigned resource identifiers, instructions and completion
  stay in the existing encrypted exercise payload.
- **Access:** The client's own Explore view uses the existing exercise
  access grant and audit. The assignment's therapist can already read the
  completion state through their assigned exercises.
- **Consent:** The client explicitly marks or clears their completion.
- **Sent outside:** Nothing from assignment data. Source links omit referrers.
- **Retention:** Existing exercise retention and account deletion apply.
