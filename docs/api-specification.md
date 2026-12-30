# API Specification

The API as built. The exact, always current contract is the OpenAPI document: interactive at `http://localhost:8000/api/docs` while the backend runs, and stored in `frontend/openapi.json`. CI fails when that file is out of date. [Part 6](architecture/06-api.md) holds the original design.

## 1. Basics

| Topic | Rule |
|---|---|
| Base path | `/api/v1` |
| Format | JSON. Files are sent as `multipart/form-data` |
| Money, points, rates | Decimal strings such as `"65000.00"`. Requests may use strings or numbers. Use strings |
| Dates | `YYYY-MM-DD`, a calendar day in India |
| Instants | ISO 8601 in UTC |
| Unknown fields | Refused |
| Lists that grow | `limit` and `before`; the answer has `next_before`, or `null` at the end |

### Signing in

`POST /auth/login` sets the cookie `cm_session` (14 days). `POST /admin/auth/login` sets `cm_admin_session` (8 hours). They are separate: a user session never opens an admin route.

Every `POST`, `PUT`, `PATCH` and `DELETE` needs the header `X-CardMetric-Request: 1`. If the browser sends an `Origin`, it must be the app's own address. Otherwise the answer is `403 CROSS_SITE_REQUEST`.

```bash
curl -c jar -H 'X-CardMetric-Request: 1' -H 'Content-Type: application/json' \
  -d '{"email":"demo@example.com","password":"cardmetric-demo"}' \
  http://localhost:8000/api/v1/auth/login
curl -b jar http://localhost:8000/api/v1/cards
```

### Errors

`application/problem+json`:

```json
{
  "type": "urn:cardmetric:error:VALIDATION_FAILED",
  "title": "Some details need attention",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "detail": "Enter a value per point",
  "request_id": "dbb5a6f06f414739",
  "errors": [{ "field": "custom_inr_per_point", "message": "Enter a value per point" }]
}
```

| Status | Codes |
|---|---|
| 400 | `INVALID_LINK` |
| 401 | `UNAUTHENTICATED`, `INVALID_CREDENTIALS` |
| 403 | `FORBIDDEN`, `EMAIL_NOT_VERIFIED`, `CONSENT_REQUIRED`, `MAKER_CHECKER_VIOLATION`, `CROSS_SITE_REQUEST` |
| 404 | `NOT_FOUND`. Also for another person's records |
| 409 | `CONFLICT`, `NO_VERIFIED_RULES`, `NO_POINTS`, `DUPLICATE_REWARD`, `OVERLAPPING_VALIDITY`, `ILLEGAL_STATE_TRANSITION` |
| 411, 413, 415 | `LENGTH_REQUIRED`, `PAYLOAD_TOO_LARGE`, `UNSUPPORTED_MEDIA_TYPE` |
| 422 | `VALIDATION_FAILED`, `RULE_PROBLEMS`, `NO_CARDS` |
| 429 | `RATE_LIMITED` with `Retry-After` |
| 500, 503 | `INTERNAL`, `UNAVAILABLE`, `RECEIPTS_OFF` |

### Limits per address

| Requests | Limit |
|---|---|
| User login | 20 in 5 minutes |
| Admin login | 10 in 5 minutes |
| Register, reset password, change password, delete account, export | 10 in 10 minutes |
| Request a new link | 5 in 10 minutes |
| Compare, insights, links | 60 a minute |
| Saving purchases and rewards | 120 a minute |
| Card advice | 20 a minute |
| Receipt upload, simpler wording | 10 a minute |

JSON bodies may have up to 256 KB, receipts 5 MB, and source documents 10 MB.

## 2. Public

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | The app and its database answer |
| POST | `/auth/register` | Create an account. The answer does not reveal whether the email is already used |
| POST | `/auth/verify-email` | Confirm the email with the link's token |
| POST | `/auth/resend-verification` | New confirmation link |
| POST | `/auth/forgot-password`, `/auth/reset-password` | Password recovery. A reset signs out every session |
| POST | `/auth/login`, `/auth/logout` | Session |
| GET | `/auth/session` | The signed-in user, or `null` for a visitor |

Outside production, when no mail server is set, the link is part of the answer so that it can be shown on screen.

## 3. User

All routes below need a user session and only ever return the user's own records.

### Account

| Method | Path | Purpose |
|---|---|---|
| GET, PATCH | `/users/me` | Read or change the profile |
| PUT | `/users/me/preferences` | Redemption style: `CONSERVATIVE`, `PRACTICAL`, `TRAVEL`, `CUSTOM` |
| PUT | `/users/me/facts` | Yes/no facts such as a membership. `null` removes one |
| PUT | `/users/me/consents` | `REWARD_REMINDERS`, `AI_NARRATION` |
| POST | `/users/me/password` | Change the password. Signs out other sessions |
| GET | `/users/me/export` | Everything stored about the user, as one JSON file |
| POST | `/users/me/deletion` | Delete the account. Needs the password |
| GET | `/dashboard` | Summary for the start page |

### Cards and shops

| Method | Path | Purpose |
|---|---|---|
| GET | `/cards/catalog` | Search cards by `q` and `issuer` |
| GET | `/cards/catalog/{slug}` | Card with its terms and sources |
| GET, POST | `/cards` | Own cards. Adding needs `card_slug`; `nickname` and `statement_day` are optional |
| PATCH, DELETE | `/cards/{card_id}` | Change or remove |
| GET | `/cards/{card_id}/details`, `/rules`, `/redemption-options` | Terms of an own card |
| GET | `/merchants`, `/categories` | Shops by `q`, spending categories |

### Smart Purchase

| Method | Path | Purpose |
|---|---|---|
| POST | `/shopping-links/parse` | Shop and product words from a pasted address. The page is never opened |
| GET | `/purchases/limits` | Limits of the user's cards on a day, with recorded use |
| POST | `/purchases/compare` | Compare cards for one purchase |
| POST | `/purchases/{id}/answers` | Answer questions. Creates a new comparison linked to the first |
| GET | `/purchases/history`, `/purchases/{id}` | Earlier comparisons |
| GET | `/purchases/{id}/options/{option_id}/explanation` | Steps, sources, conditions, point values |
| POST | `/purchases/{id}/options/{option_id}/reword` | Optional simpler wording. Needs consent and a configured model |
| POST | `/rewards/valuate` | Value of a number of points |

Request:

```json
{
  "product": "Phone",
  "merchant_slug": "gadgethub",
  "category": "SMARTPHONES",
  "amount": "65000.00",
  "purchase_date": "2026-12-30",
  "channel": "ONLINE",
  "payment_mode": "FULL"
}
```

Optional: `card_ids`, `emi_months` (3, 6, 9, 12, with `NO_COST_EMI`), `cap_usage`, `checkout_offer` (an offer the user saw, marked as not verified).

Answer, shortened:

```json
{
  "id": "01a2c614-…",
  "options": [{
    "id": "01a2c614-…",
    "card": { "name": "Voyager Gold", "is_demo": true },
    "confidence": "MEDIUM",
    "amount_payable": "65000.00",
    "points": "6125",
    "reward_value": "2000.65",
    "effective_cost": "62999.35",
    "effective_cost_high": "64469.22",
    "assumptions": [{ "text": "…", "key": "CAP_REACHED:…", "question": "…" }]
  }],
  "not_compared": [{ "card": { "name": "Regalia Gold" }, "reason": "Nobody has verified this card's reward terms for that date yet, so it can't be compared." }],
  "rankings": {
    "lowest_payable": { "option_ids": ["…"], "practically_equal": true },
    "highest_reward": { "option_ids": ["…"], "practically_equal": false },
    "lowest_effective_cost": { "option_ids": ["…"], "practically_equal": false }
  },
  "questions": [{ "key": "CAP_REACHED:…", "text": "…", "if_answer": true, "winner_becomes": "ClickMax" }]
}
```

### Purchases and verification

| Method | Path | Purpose |
|---|---|---|
| GET | `/transactions` | Filter by `card_id` and `status` |
| POST | `/transactions` | Record a purchase. `client_key` is a UUID made by the client: sending it twice saves once |
| GET, PATCH, DELETE | `/transactions/{id}` | Read, correct, remove |
| POST | `/transactions/{id}/adjustments` | `REFUND`, `REVERSAL` or `CHARGEBACK` |
| DELETE | `/transactions/{id}/adjustments/{adjustment_id}` | Remove it |
| POST | `/transactions/{id}/actual-rewards` | Enter rewards that arrived |
| DELETE | `/transactions/{id}/actual-rewards/{reward_id}` | Remove them |
| GET | `/reconciliations` | Verification dashboard by group |
| POST | `/reconciliations` | Check a purchase again |
| GET | `/reconciliations/{id}` | One report |
| POST | `/reconciliations/{id}/answers` | `YES`, `NO` or `NOT_SURE` for each question |

Statuses: `AWAITING_REWARDS`, `MATCHED`, `EXPLAINED_DIFFERENCE`, `NEEDS_INVESTIGATION`, `INSUFFICIENT_INFORMATION`, `INVALIDATED_BY_REFUND`.

### Receipts

| Method | Path | Purpose |
|---|---|---|
| GET | `/receipts` | Receipts waiting for review |
| POST | `/receipts/upload` | One file: JPG, PNG, WebP or PDF |
| GET | `/receipts/{id}`, `/receipts/{id}/picture` | Suggested values, picture |
| POST | `/receipts/{id}/confirm` | Record the purchase with values the user checked, including the card. Deletes the file |
| DELETE | `/receipts/{id}` | Discard. Deletes the file |

### Insights and advice

| Method | Path | Purpose |
|---|---|---|
| GET | `/portfolio/insights`, `/portfolio/spending-analysis` | `months`: 3, 6 or 12 |
| GET, PUT | `/portfolio/spend-profile` | Declared monthly spending per category |
| POST | `/advisor/analyze` | Test every verified card the user does not hold |
| GET | `/advisor/recommendations`, `/advisor/recommendations/{id}` | Inbox and calculation |
| POST | `/advisor/recommendations/{id}/feedback` | `SAVED` or `DISMISSED` |

## 4. Administration

All paths start with `/admin`. **E** needs the editor role and **R** the reviewer role. Routes without a letter are open to every administrator.

| Method | Path | Role | Purpose |
|---|---|---|---|
| POST, GET | `/auth/login`, `/auth/logout`, `/auth/me` | | Session |
| GET | `/overview` | | Open work |
| GET, POST | `/issuers` | E to create | Banks |
| GET | `/merchants` | | Shops |
| GET, POST, PATCH | `/cards`, `/cards/{id}` | E to change | Card catalogue |
| POST | `/cards/{id}/rule-versions` | E | New draft, optionally a copy |
| GET | `/rule-versions/{id}` | | Content, problems, changes |
| PUT | `/rule-versions/{id}/content` | E | Save a draft |
| DELETE | `/rule-versions/{id}` | E | Delete a draft |
| POST | `/rule-versions/{id}/submit` | E | Send for review. Refused while problems remain |
| POST | `/rule-versions/{id}/approve`, `/reject`, `/publish` | R | Never by the author |
| POST | `/rule-versions/{id}/verifications` | R | Confirm that terms are still correct |
| GET | `/sources`, `/sources/{id}` | | Documents |
| POST | `/sources/text`, `/sources/pdf` | E | Add a document |
| POST | `/sources/{id}/citations` | E | Quote it |
| POST | `/sources/{id}/extract` | E | Suggest rules |
| POST | `/candidates/{id}/accept`, `/reject` | E | Move a suggestion into a draft, or drop it |
| GET | `/offers`, `/offers/{id}` | | Offers |
| POST, PUT, DELETE | `/offers`, `/offers/{id}`, `/offers/{id}/submit` | E | Prepare an offer |
| POST | `/offers/{id}/publish`, `/reject`, `/withdraw` | R | Decide. Never publish an own offer |
| PUT | `/offers/{id}/compatibility` | R | Confirm that two offers combine |
| GET | `/audit-logs`, `/audit-logs/integrity` | R | Log, and check of its hash chain |

There is no admin route that reads a user's cards, purchases or rewards.

## 5. Changing the API

```bash
scripts/generate-api-types.sh   # updates frontend/openapi.json and the TypeScript types
```
