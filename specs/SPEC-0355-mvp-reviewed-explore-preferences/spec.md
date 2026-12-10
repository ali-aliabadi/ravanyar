---
id: SPEC-0355
title: Let clients limit Explore recommendations to reviewed listings
status: draft
goal: 2
data: clinical
---

# Let clients limit Explore recommendations to reviewed listings

Clients can restrict topic-based recommendations to sources whose current
catalog listing has a Ravanyar review. This supports control over recommended
content in MVP capability 4.

## Acceptance criteria

- Clients can enable or turn off the setting alongside their topic preferences. It persists across visits for the same account.
- The setting applies only to topic recommendations. The general catalog, assigned resources, existing dismissals, and private feedback retain their behavior.
- A source whose catalog revision no longer has a current review does not qualify when Explore reloads. No unreviewed sources appear as a fallback.
- Existing topic preferences keep working. Turning off recommendations clears the topic choices, review setting, and dismissals.

## Data

- **Stored:** One explicit review preference next to the existing saved topics.
- **Encrypted:** The setting uses the existing ciphertext under the owner's data key.
- **Access:** Only the owner can read or change the preference.
- **Consent:** Saving this control is explicit. No records, feedback or health inferences enter the recommendation rule.
- **Retention:** Clearing topics or erasing the account clears the preference.
- **Sent outside:** None.
