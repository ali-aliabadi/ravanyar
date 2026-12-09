---
id: SPEC-0271
title: Open the source-linked educational questions directly from the client guide
status: draft
goal: 2
data: none
---

# Open the source-linked educational questions directly from the client guide

Supports the educational part of capabilities 4 and 5. A client can open the existing
educational questions from the guide and filter them by published topic without starting
a conversation or loading private recommendation settings.

## Acceptance criteria

- The client guide reaches the dedicated Persian page. Explore's existing question panel
  continues to use the same fixed answers and catalog sources.
- Choosing a topic or expanding a question is local to the page. A withdrawn source hides
  its question on both surfaces. Original publisher links require a deliberate click and
  carry no referrer.
- The page links to the existing therapist directory and offers no free text, generated
  content, intake, diagnosis, or claim of human monitoring.

## Data

The page fetches the published resource catalog and keeps topic selection in memory. No
selection, response, clinical information or private preferences are loaded or stored.
