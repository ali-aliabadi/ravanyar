# Plan

Store a nullable opaque revision on journal entries. Lock the owner and entry
before editing and check the active grant and the submitted revision. Reuse the
entry lock and revision during share consent. Preserve existing legacy requests
for entries with no recorded revision.
