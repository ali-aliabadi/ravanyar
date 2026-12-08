# Plan

Extend the existing encrypted shortlist values to support a fixed status. Accept the older
string revision when a saved entry has no status. Change state only after verifying owner,
saved revision and current publication under the same locks already used for saving.
