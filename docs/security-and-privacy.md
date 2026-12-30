# Security and Privacy

What the app does today, and what must be added before real people use it. The legal background and the target design are in [Part 12](architecture/12-security-privacy.md). Nothing here is legal advice.

## 1. What is never asked or stored

Card numbers, including the last four digits, expiry date, CVV, OTP, UPI PIN, banking or email passwords, PAN, Aadhaar and full statements.

- The database has no column for them.
- Free text is searched for card numbers (13 to 19 digits with a valid checksum) and refused.
- Long numbers read from a receipt are replaced with "[number hidden]" before anything is stored or shown.
- There is no connection to a bank, Gmail, SMS or UPI.

## 2. What is stored

| Data | Why | Kept until |
|---|---|---|
| Name, email, password hash | Account | Account deletion |
| Card products held, nickname, statement day | Comparison | Account deletion |
| Purchases, refunds, rewards | Verification | The user removes the purchase or the account |
| Comparisons and calculations | Explanation and history | Account deletion |
| Memberships and monthly spending the user stated | Rates and advice | The user removes them |
| Receipt file | Suggesting values | Confirm or discard, otherwise 7 days |
| Consents | Proof of what was agreed | Account deletion |
| Audit log | Traceability | Not deleted. Holds random ids and keyed hashes of addresses, no names or amounts of users |

In **Settings**, a person can download all of it as one file, withdraw each optional consent, and delete the account. Deletion happens at once and cannot be undone.

## 3. Protection in the app

| Area | Measure |
|---|---|
| Passwords | Argon2. At least 10 characters; common ones are refused. Login takes the same time for unknown accounts |
| Sessions | Random token in an `HttpOnly`, `SameSite=Lax` cookie, `Secure` in production. Only its hash is stored. Reset ends all sessions, change ends the others |
| Email links | Random, stored as a hash, used once. Valid 24 hours for confirmation and 1 hour for a reset |
| Ownership | Each query is limited to the signed-in user. Another person's record answers 404. Tested for every kind of record |
| Cross-site requests | Custom header plus `Origin` check |
| Browser | Content Security Policy, no framing, no content sniffing, HSTS in production |
| Input | Strict schemas that refuse unknown fields, limits on length, size and value |
| Rate limits | Per address, stricter for login and links |
| Errors and logs | No stack traces, bodies, emails or amounts. A request id connects the two. Query parameters are hidden from database errors |
| Shopping links | Only the address text is read. The server never opens it |

### Uploaded files

Type is checked from the content, not the name. Pictures above 40 megapixels and PDFs that need a password or have more than 5 pages are refused. Pictures are saved again as new files, which removes location data. Files get random names in a private folder and are served only to their owner. Text recognition runs on the same server; no outside service receives a receipt.

### Administration

- Accounts are separate from users and are created on the server only.
- Editors prepare, reviewers decide. The author can never approve or publish, which the database also enforces.
- Published terms and offers cannot be edited.
- Each action goes to an append-only log whose entries are chained by hash. The audit page checks the chain.
- Administrators cannot see users' cards, purchases or rewards.

### Optional language model

Off by default. The app is complete without it.

| Use | What is sent | Guard |
|---|---|---|
| Suggest rules from a bank's public document | Text of that document | Quote must exist in the document, then a person edits and a second one approves |
| Simpler wording of an explanation | Sentences with card name and amounts of one result, only with the user's consent | Every number must already be in the original, and promises are refused. Otherwise nothing is shown |

A model never calculates, chooses a card, or publishes.

## 4. Secrets

- `.env` files are ignored by Git. `.env.example` files hold no real values.
- With `APP_ENV=production`, the app refuses to start with the development secret, a short secret, addresses without HTTPS, or no mail server. API documentation is switched off and demo data cannot be added.
- Demo accounts exist only in local databases.

## 5. Before going live

Not built, and needed for real users:

| Topic | What to do |
|---|---|
| Legal | A lawyer must review the notice, terms, consent, and how the one-year retention in the DPDP Rules fits with immediate deletion |
| Incident process | Written procedure with contacts, including reports to CERT-In and to users |
| Administrator sign-in | A second factor. Until then, keep the admin area behind a VPN or an access proxy |
| Hosting | HTTPS, encrypted disk and backups in India, tested restore, monitoring |
| Database | A separate role without schema rights for the app |
| More than one API process | Rate limits are kept in memory, so move them to a shared store or the load balancer |
| Uploads | A malware scan, if other people will ever open the files |
| Content Security Policy | Nonces instead of `'unsafe-inline'` for scripts |
| Review | An independent security test |

## 6. Reporting a problem

Report weaknesses privately to the repository owners. Do not open a public issue with details.
