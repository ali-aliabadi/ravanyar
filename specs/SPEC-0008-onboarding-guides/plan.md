---
id: SPEC-0008
---

## Approach

Use the existing role-specific navigation to add one guide tab. Render static Persian text
and links with `h()`. Keep the existing landing tabs and consent flow.

## Risks

The guidance can drift as actions change. Check each link against the signed-in role's tabs.
