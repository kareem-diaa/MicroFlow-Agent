# Security

| Risk | Control | Test |
|---|---|---|
| Stolen database | AES-256-GCM, one key per field, wrapped by a master key | `test_security.py` |
| Stolen cache | Redis values are encrypted and authenticated | `test_redis_values_are_encrypted_and_authenticated` |
| Edited history | Hash-chained audit log | `test_audit_chain_detects_direct_database_tampering` |
| Seeing another business | Every request is checked against the user's businesses | `test_tenant_isolation` |
| Too much power for one person | Owner approves, advisor reviews, auditor only reads | `test_full_owner_flow` |
| Model invents a number | Number check, then offline planner | `test_invented_number_is_rejected_and_corrected` |
| Model tries to act | No such tool exists; questions get read-only tools | `test_questions_cannot_create_drafts_and_unknown_tools_are_refused` |
| Names sent to a model abroad | Replaced by labels | `test_customer_names_never_reach_the_model` |
| Hostile files | Size limits, no XML entities, zip-bomb guard | `test_xxe_and_entity_expansion_rejected` |
| Password guessing | Lock after 5 failures | `test_login_lockout` |

## Not done yet

- No independent penetration test.
- The audit log cannot be edited silently, but its latest hash is not yet stored outside the database.
- Two-factor sign-in, key rotation and rate limits per user are planned.
- Demo users share one public password. `MICROFLOW_SEED_DEMO=0` turns them off.

The full v0.1 self-assessment is in `docs/archive/v0.1/`.
