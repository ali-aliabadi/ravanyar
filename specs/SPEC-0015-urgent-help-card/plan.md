---
id: SPEC-0015
---

## Approach

Render the fixed card in the shared shell and use the existing native dialog pattern. Keep the
trigger visible alongside the account actions on desktop and mobile. Focus Close when opened
and keep the telephone link explicit.

## Risks

The number is country-specific and can change. Label its jurisdiction and verify it when
updating the card. Tests check the link without placing a call.
