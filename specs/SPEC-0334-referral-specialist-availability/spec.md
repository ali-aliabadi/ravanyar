---
id: SPEC-0334
title: Filter referral candidates by published availability
status: draft
goal: 3
data: none
---

# Filter referral candidates by published availability

Therapists can look for an approved referral candidate who has a public
appointment slot in the next seven days. This supports capabilities 17 and 19.

## Acceptance criteria

- The filter is optional and combines with the existing name and specialty filters in new and replacement referrals.
- It uses existing bookable slot rules and excludes the current therapist and prior recipient as before.
- Choosing the filter does not create a referral, reserve a slot, or pass clinical information into search.

## Data

- **Stored:** Nothing new. The filter is temporary.
- **Encrypted:** The search reads approved public profiles and bookable slot availability.
- **Consent:** Existing referral proposal and client sharing consent stay in place.
- **Retention:** Nothing new.
- **Access:** The filter uses the existing signed-in directory scope.
- **Sent outside:** Nothing.
