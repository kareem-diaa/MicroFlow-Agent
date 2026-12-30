# Security

| Risk | Control | Test |
|---|---|---|
| Stolen database | AES-256-GCM, one key per field, wrapped by a master key | `test_security.py` |
| Stolen cache | Redis values are encrypted and authenticated | `test_redis_values_are_encrypted_and_authenticated` |
| Edited history | Hash-chained audit log | `test_audit_chain_detects_direct_database_tampering` |
| Seeing another business | Every request is checked against the user's businesses | `test_tenant_isolation` |
| Too much power for one person | Owner approves, advisor reviews, auditor only reads | `test_full_owner_flow` |
| Model invents or swaps a number, or claims something was sent | Its own words are never shown; code writes every fact | `test_the_models_own_words_are_never_shown` |
| Cost shown without its risk | Facts that belong together are shown together | `test_a_cost_cannot_be_shown_without_its_risk_and_assumption` |
| "Approved" that is not true | Only database counts may say it | `test_approved_and_sent_come_only_from_the_database` |
| Model tries to act | No such tool exists; questions get read-only tools | `test_questions_cannot_create_drafts_and_unknown_tools_are_refused` |
| Names sent to a model abroad | Labels for uploaded names and invoice numbers; unknown words in a question are hidden | `test_uploaded_names_and_invoice_numbers_never_reach_the_model`, `test_a_name_on_no_list_is_hidden_anyway` |
| Instruction hidden in an uploaded file | Uploaded text never reaches the model; strange invoice numbers are refused | `test_an_instruction_hidden_in_an_uploaded_file_does_not_reach_the_model` |
| Weak or shared secrets in a deployment | The API refuses to start | `test_deployment_settings.py` |
| Hostile files | Size limits, no XML entities, zip-bomb guard | `test_xxe_and_entity_expansion_rejected` |
| Password guessing | Lock after 5 failures | `test_login_lockout` |

## Not done yet

- A name in a question that is also an ordinary word can still pass, for example "رمضان" or "كامل".
- No independent penetration test.
- The audit log cannot be edited silently, but its latest hash is not yet stored outside the database.
- Two-factor sign-in, key rotation and rate limits per user are planned.
- Demo users share one public password. They exist only in local mode, which the public demo with synthetic data also uses.

The full v0.1 self-assessment is in `docs/archive/v0.1/`.
