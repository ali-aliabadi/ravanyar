---
id: SPEC-0039
title: Categorize and filter private journal entries
status: draft
goal: 2
data: clinical
---

Clients can choose a private category for a new text entry or assign and clear categories on
existing text or audio entries. The journal can show the entries in a selected category.

## Acceptance criteria

- [ ] A client can create, change and remove the category on their own entries.
- [ ] The journal can filter by category across pages. Uncategorized entries still appear in the full list.
- [ ] Other clients and therapists cannot read or change a category. Sharing a text entry shares the text only.
- [ ] The label is encrypted. A scoped keyed index supports filtering, and the category is sent in the request body.

## Data

- **Stored:** Optional encrypted category and account-scoped keyed category lookup alongside the existing entry.
- **Encrypted:** The category uses the client’s data key and entry-specific associated data.
- **Consent:** Categorization is an explicit client choice. Existing text-sharing consent does not include categories.
- **Retention:** Clearing removes the category and index. Entry and account deletion remove both together with the journal data.
- **Access:** Owner only. Opening or filtering entries uses the journal access log.
- **Sent outside:** Categories and selected filters stay within Ravanyar.
