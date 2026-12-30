# Database Schema

The database as built: PostgreSQL 17, 42 tables, created by six Alembic migrations in `backend/migrations/versions/`. The models are in `backend/app/models/`. CI fails when models and migrations differ. The longer design, including tables planned for later, is in [Part 4](architecture/04-database.md).

## 1. Conventions

| Topic | Rule |
|---|---|
| Money | `NUMERIC(14,2)` |
| Points and other reward quantities | `NUMERIC(16,4)` |
| Rates and value per point | `NUMERIC(12,6)` |
| Primary keys | Time-ordered UUIDs created by the app. Exceptions: `audit_logs` (number), `spend_categories` (key), and join tables with composite keys |
| Instants | `TIMESTAMPTZ` in UTC |
| Business dates | `DATE`, meaning a calendar day in India |
| Fixed lists | Text with a `CHECK` constraint |
| Extensions | `citext` (emails), `pg_trgm` (search), `btree_gist` (no overlapping versions) |

There is no column for a card number, the last four digits, CVV, OTP, PIN or a bank password.

## 2. ER diagrams

### Accounts and card knowledge

```mermaid
erDiagram
    users ||--o{ user_consents : gives
    users ||--o{ user_facts : states
    users ||--o{ account_tokens : receives
    users ||--o{ auth_sessions : opens
    admin_users ||--o{ auth_sessions : opens
    users ||--o{ user_cards : holds
    card_products ||--o{ user_cards : "is held as"
    card_issuers ||--o{ card_products : issues
    card_products ||--o{ card_rule_versions : "has terms"
    card_rule_versions ||--o{ reward_rules : contains
    card_rule_versions ||--o{ reward_caps : contains
    card_rule_versions ||--o{ card_fee_rules : contains
    card_rule_versions ||--o{ redemption_options : contains
    card_rule_versions ||--o{ rule_sets : contains
    card_rule_versions ||--o{ rule_unmodelled_terms : contains
    card_rule_versions ||--o{ rule_test_cases : "is proven by"
    card_rule_versions ||--o{ source_verifications : "is rechecked by"
    reward_caps |o--o{ reward_rules : limits
    reward_rules ||--o{ reward_conditions : "applies when"
    card_fee_rules ||--o{ reward_conditions : "applies when"
    source_documents ||--o{ source_citations : "is quoted by"
    source_documents ||--o{ extraction_candidates : suggests
    source_citations |o--o{ reward_rules : supports
    source_citations |o--o{ merchant_offers : supports
    card_issuers |o--o{ source_documents : publishes
```

### Purchases, rewards and advice

```mermaid
erDiagram
    users ||--o{ purchase_scenarios : compares
    purchase_scenarios ||--o{ purchase_option_results : "gives options"
    purchase_scenarios |o--o{ purchase_scenarios : "is refined by"
    calculation_traces |o--o{ purchase_option_results : explains
    card_rule_versions |o--o{ purchase_option_results : "is used by"
    users ||--o{ user_transactions : records
    user_cards ||--o{ user_transactions : "pays for"
    purchase_scenarios |o--o{ user_transactions : "leads to"
    user_transactions ||--o{ transaction_adjustments : "is refunded by"
    user_transactions ||--|{ reward_predictions : expects
    user_transactions ||--o{ actual_rewards : earned
    user_transactions ||--|{ reward_reconciliations : "is checked by"
    reward_predictions |o--o{ reward_reconciliations : "is compared in"
    calculation_traces ||--o{ reward_predictions : explains
    card_rule_versions ||--o{ reward_predictions : "is used by"
    users ||--o{ receipts : uploads
    user_transactions |o--o{ receipts : "comes from"
    users ||--o{ spend_profiles : declares
    users ||--o{ card_recommendations : receives
    card_products |o--o{ card_recommendations : suggests
    users ||--o{ reward_valuation_records : "values points"
    merchants ||--o{ merchant_aliases : "is also called"
    merchants ||--o{ merchant_mcc_evidence : "is classified by"
    merchants |o--o{ merchant_offers : "has offers"
    merchant_offers ||--o{ offer_compatibility : "combines with"
    spend_categories ||--o{ merchants : groups
    merchants |o--o{ user_transactions : "is paid in"
```

## 3. Tables

### Accounts (migration 0001)

| Table | Contents | Important rules |
|---|---|---|
| `users` | Email, password hash, name, redemption style | Email unique, ignoring case |
| `admin_users` | Separate administrator accounts with roles | No link to `users` |
| `auth_sessions` | Hash of the session token, expiry | Belongs to exactly one user or one administrator |
| `account_tokens` | Hash of one-time email links | Purpose, expiry, used once |
| `user_consents` | Each consent given or withdrawn, with the notice version | The latest row per purpose is valid |
| `user_facts` | Yes/no facts that change rewards, such as a membership | One row per user and fact |
| `audit_logs` | Administrator actions and account events | Append-only, chained by hash |

### Card knowledge (0002)

| Table | Contents | Important rules |
|---|---|---|
| `card_issuers`, `card_products` | Banks and cards. `is_demo` marks fictional ones | Issuer, name and network are unique together |
| `card_rule_versions` | One set of terms with its validity and review state | See section 4 |
| `reward_rules` | Earning rules and exclusions | An earning rule needs a unit and a rate |
| `reward_conditions` | Typed conditions of a rule or a fee | Belongs to exactly one of them |
| `reward_caps` | Limits per period, shared by rules that name them | |
| `card_fee_rules` | Joining, yearly, payment and EMI fees, waiver amount | |
| `redemption_options` | Ways to use points, with value, fee and restrictions | |
| `rule_sets` | Merchant and MCC lists used by conditions | |
| `rule_unmodelled_terms` | Terms shown to users because they are not calculated | |
| `source_documents` | Text of an official document with address, date and SHA-256 | The same content is stored once |
| `source_citations` | Quoted sentence with its page | The quote is checked against the document |
| `source_verifications` | Later confirmations that terms are still correct | |
| `extraction_candidates` | Suggested rules waiting for a person | Never used in calculations |
| `merchants`, `merchant_aliases`, `merchant_mcc_evidence`, `spend_categories` | Shops, their other names, observed category codes | |
| `user_cards` | Cards a person holds: product, nickname, statement day | A card is active once per user |

### Comparison (0003)

| Table | Contents | Important rules |
|---|---|---|
| `merchant_offers` | Shop and bank offers with dates and conditions | Published only with a source and a second person |
| `offer_compatibility` | Pairs of offers confirmed to combine | No row means not combined |
| `rule_test_cases` | Purchases worked out by hand for a version | |
| `tax_rates` | GST by start date | |
| `purchase_scenarios` | One comparison: inputs, rankings, questions | |
| `purchase_option_results` | Result of each card and offer set | Keeps the rule version used |
| `calculation_traces` | Complete inputs and steps, hash, engine version | Cannot be updated |
| `reward_valuation_records` | Point values the user looked up | |

### Verification (0004)

| Table | Contents | Important rules |
|---|---|---|
| `user_transactions` | A recorded purchase | `client_key` prevents double saving |
| `transaction_adjustments` | `REFUND`, `REVERSAL` or `CHARGEBACK` | |
| `reward_predictions` | Expected, lowest and highest rewards | Numbered, cannot be updated |
| `actual_rewards` | Rewards that arrived | |
| `reward_reconciliations` | Status, causes and report of each check | Numbered, cannot be updated |

### Advice (0005) and receipts (0006)

| Table | Contents | Important rules |
|---|---|---|
| `spend_profiles` | Monthly amount per category stated by the user | |
| `card_recommendations` | Suggestion or "no new card needed", with its calculation | At most one open card suggestion per user |
| `receipts` | Read lines and suggested values until confirmed | Emptied after confirmation. The file name is random |

## 4. Rule versions

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> IN_REVIEW: submit
    IN_REVIEW --> DRAFT: reject
    IN_REVIEW --> APPROVED: approve, second person
    APPROVED --> DRAFT: reject
    APPROVED --> PUBLISHED: publish with dates
    PUBLISHED --> SUPERSEDED: corrected
    SUPERSEDED --> [*]
```

A version has two time ranges. `valid_period` says for which purchase dates the terms hold. `knowledge_period` says when CardMetric considered them correct. A purchase of last March is therefore checked with the terms of last March, and a later correction does not erase what was believed before.

| Guard in the database | Effect |
|---|---|
| `no_overlapping_published` (exclusion constraint) | Two published versions of a card cannot cover the same day |
| `maker_checker` (check) | The author cannot be the reviewer. Also for offers |
| `rule_version_immutable` (trigger) | A published version can only be ended or superseded. Only drafts can be deleted |
| `*_draft_only` (triggers on eight tables) | Rules, limits, fees, examples and lists change only while the version is a draft |
| `offer_immutable` (trigger) | A published offer can only be withdrawn |
| `trace_immutable`, `reward_predictions_immutable`, `reward_reconciliations_immutable` (triggers) | Results cannot be rewritten |
| `audit_logs_append_only` (trigger) | Log entries cannot be changed or deleted |

## 5. Deleting data

- Deleting an account removes the `users` row. Every table with personal data is connected with `ON DELETE CASCADE`, so everything goes in one transaction. Receipt files are deleted right after it.
- Card knowledge uses `ON DELETE RESTRICT`, so it cannot disappear while a result refers to it.
- Removing a card sets `removed_at`, because older purchases still need it.
- The audit log keeps the fact that an account was deleted, with its random id and no personal details.

## 6. Differences from the design in Part 4

| Design | Built |
|---|---|
| Encrypted notes with a key per user | Plain `note` of up to 500 characters. Text that contains a card number is refused |
| Statement tables | Not built. Rewards are entered per purchase |
| Background job tables | Not built. One daily command does this work |
| Portfolio snapshots, advisor runs | Not stored. Insights are calculated when opened |
| Separate database roles | One role. See [security and privacy](security-and-privacy.md) |

## 7. Working with migrations

```bash
cd backend
uv run alembic upgrade head                          # apply
uv run alembic revision --autogenerate -m "Subject"  # draft a new one, then read it
uv run alembic check                                 # models and migrations match
```

Triggers and extensions are not detected automatically and must be written by hand.
