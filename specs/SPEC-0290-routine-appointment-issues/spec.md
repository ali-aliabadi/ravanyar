---
id: SPEC-0290
title: Report a routine scheduling or late-start issue
status: draft
goal: 1
data: identifying
---

# Report a routine scheduling or late-start issue

Supports capabilities 2 and 18. The private appointment report includes two
fixed options for scheduling changes and late starts. The feedback page links
to the report and keeps its separate rating and rating-share controls.

## Acceptance criteria

- Both participants keep access to the existing reporting flow and window. The
  new options work alongside the technical categories and need no free text.
- Saved reports remain private until shared. Sharing shows just the chosen category
  and the existing review metadata to an internal reviewer. Changing a category
  removes the old disclosure until the owner explicitly shares again.
- Review and withdrawal continue to leave the appointment, rating and clinical record
  independent. The app sends no external notification or content.

## Data

- **Stored:** two additional fixed options in the existing encrypted category.
- **Encrypted:** the current report's application-level encryption and binding apply.
- **Access:** the reporter and an internal reviewer with a current consent grant only.
- **Consent:** the existing explicit review opt-in still covers the selected category.
- **Retention:** existing report withdrawal and either party's account erasure apply.
- **Sent outside:** none.
