---
id: SPEC-0010
---

| Task | Acceptance check |
|---|---|
| Add encrypted entry endpoints | `test_journal_owner_can_write_read_and_delete`, `test_journal_rejects_empty_text_without_echo` |
| Keep entries private and account-bound | `test_journal_denies_other_accounts`, `test_account_deletion_removes_journal` |
| Add the Persian text journal view | Firefox with invented entries. Write, open and delete an entry, then navigate away and check that the view clears. |
