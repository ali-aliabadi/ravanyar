# Plan

Generate the code at download time using the existing keyed hash with a
separate purpose prefix. Bind it to the account, authorized resource,
and edition. Append the code to the plain-text attachment.

## Data

**Identifying:** No direct identifiers exported. A keyed copy code is
derived from opaque account and resource IDs and edition. It is sent
only in the entitled learner's attachment. No copy code is stored or
logged, and no other party receives the inputs or the code.
**Clinical:** None. Attachments contain reviewed educational content.
