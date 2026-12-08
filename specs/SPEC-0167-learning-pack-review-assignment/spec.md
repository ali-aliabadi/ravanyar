---
id: SPEC-0167
title: Route a learning pack draft to a verified reviewer
status: draft
goal: 4
data: identifying
---

# Route a learning pack draft to a verified reviewer

Supports capability 21.

## Acceptance criteria

- An administrator can assign a draft's current revision to an active, approved
  therapist. The assignment appears in the selected therapist's review queue.
- Only that therapist can open the exact draft through the review route, and only
  while their approval and the invitation remain current.
- The therapist can record approval or request changes. If an assignment exists,
  publication requires a recorded approval for the exact draft revision.
- Stale review decisions fail. An editor can assign the revised draft again.
- Unassigned packs keep their existing editorial publication workflow.

## Data

- **Stored:** Pack ID, assigned account ID, keyed draft revision and a fixed
  decision. The assignment contains no clinical or free-text response fields.
- **Encrypted:** No names, profiles, correspondence or clinical data are stored in
  the assignment. The revision is keyed. The existing draft remains editorial content.
- **Access:** An administrator controls assignments. Only the assigned active,
  approved therapist can read the shared draft and record a decision. The public
  and purchasers cannot see assignments or reviewer identifiers.
- **Consent:** The editor selects one authorized reviewer for the editorial draft.
  The reviewer elects to submit a decision. No personal files or clinical data are shared.
- **Retention:** One active assignment per draft. Reassignment or therapist deletion
  removes the old reviewer link. Approved state becomes inaccessible to the reviewer
  when published.
- **Sent outside:** Nothing. There are no email or provider calls.
