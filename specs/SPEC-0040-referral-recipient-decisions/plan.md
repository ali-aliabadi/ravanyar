---
id: SPEC-0040
---

Reuse the existing active referral query and row locks. Accept by recording a timestamp on
the authorized referral. Decline by marking the terminal status and clearing the snapshot in
the same database update. Show the decision on the existing referral screen.
