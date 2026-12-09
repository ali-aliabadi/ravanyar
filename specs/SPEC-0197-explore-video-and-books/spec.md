---
id: SPEC-0197
title: Add publisher videos and books to Explore
status: draft
goal: 2
data: clinical
---

# Add publisher videos and books to Explore

Supports capability 4. Explore can show, filter and assign videos and books
alongside its existing guides and audio.

## Acceptance criteria

- The catalog includes a short WHO video introduction and a WHO professional
  handbook, with publisher, language and publication date.
- Clients can filter by video or book and mark a video watched or a book read.
  The existing private progress and feedback controls persist these choices.
- Existing editorial review and withdrawal apply. The UI links to the publisher
  without embedding or copying any media.

## Data

- **Stored:** Public source labels and links plus existing private reading
  progress when a client explicitly uses it.
- **Encrypted:** Existing per-owner progress encryption applies.
- **Access:** The catalog exposes public metadata. Private progress remains
  scoped to its owner and assignments use the existing therapist relationship.
- **Consent:** The user decides whether to open an external source, complete it,
  or leave private feedback.
- **Retention:** Existing progress retention and erasure apply.
- **Sent outside:** The source opens only on click with no app referrer.

## Sources

- [WHO's introduction to Doing What Matters in Times of Stress](https://www.youtube.com/watch?v=E3Cts45FNrk)
- [WHO's handbook on delivering psychological self-help](https://www.who.int/publications/i/item/9789240120785)
