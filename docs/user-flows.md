# CardMetric: User Flow Document

**Audience:** product designers and engineers building CardMetric. **Companion:** [user-flow-diagrams.md](user-flow-diagrams.md) (all Mermaid diagrams), [architecture/](architecture/README.md) (system design).

Every journey serves one of three pillars:

- **PREDICT**, before payment: which of my cards should I use?
- **VERIFY**, after rewards arrive: did I receive what the card's terms promise?
- **OPTIMIZE**, over time: am I using the right cards, and would another one really help?

---

## 1. Product Overview

CardMetric is a credit-card intelligence engine for India. A user tells it which card variants they hold and what they are about to buy. It returns three separate rankings, explains each number, remembers the prediction, and later checks it against the rewards the bank actually credited.

| Term in the interface | Meaning |
|---|---|
| Best immediate price | Lowest amount payable now: price − discounts + fees |
| Highest expected reward | Cashback + estimated rupee value of points |
| Lowest estimated effective cost | Amount payable − cashback − estimated point value |
| Expected / worst / best | The same calculation when unknown facts are treated realistically, against the user, or in the user's favour |
| Confidence | HIGH, MEDIUM or LOW, depending on what is unknown |
| Verified card information | A rule a human administrator checked against an official source |
| Assumption | Something we could not know and had to state |

## 2. Product Goals and Non-Goals

| Goals | Non-goals |
|---|---|
| Recommend the best card for one purchase in under a minute | Bill payment, payments, UPI |
| Explain every rupee and cite its source | A wallet with card images, limits or balances |
| Compare expected and actual rewards | A general expense tracker or budgeting tool |
| Say "you don't need another card" when that is true | A card marketplace earning commission |
| Work with manual entry only | Mandatory bank, Gmail or SMS access |

**Never requested:** card number (not even the last four digits), CVV, expiry, OTP, PIN, banking password, full statements. Free-text fields reject anything that looks like a card number.

## 3. User Personas

| Persona | Situation | Needs from CardMetric |
|---|---|---|
| **Riya, 27, multi-card shopper** | Four cards, buys online weekly, cannot remember caps | A fast answer on her phone at checkout |
| **Arjun, 34, points collector** | Two premium cards, redeems for travel | Honest point values and cap tracking |
| **Meera, 41, careful spender** | Suspects rewards are missing | Clear expected-versus-actual evidence and wording for her bank |
| **Dev, 24, first card holder** | One card, sees many ads for new ones | To know whether another card is worth its fee |
| **Kavya, card-rule editor (internal)** | Maintains card terms | Traceable sources and quick drafting |
| **Imran, reviewer (internal)** | Approves rules | A clear difference view and a hard stop for unsourced rules |

## 4. Main User Problems

1. Reward rates, caps and exclusions are spread across long documents and change often.
2. "10X rewards" does not say what the points are worth.
3. An offer at checkout can beat a better reward rate, and nobody does the maths at checkout.
4. Missing rewards go unnoticed because nobody wrote down what to expect.
5. New-card advertising ignores the annual fee and the cards already held.

## 5. Information Architecture

The suggested eight-item menu was reviewed and changed:

| Suggested | Decision | Reason |
|---|---|---|
| Home | **Dashboard**, whose first element is the purchase form | The product starts with a question, not with a balance |
| Smart Purchase | Kept, second item and a permanent button on every screen | It is the primary experience |
| My Cards | Moved to the end of the menu | Cards are an input, not the product |
| Purchase History | Renamed **Purchases** | Shorter, and recording also lives here |
| Reward Intelligence | Split into **Verification** and **Point valuation** under "Rewards" | They answer different questions |
| Portfolio Insights, Card Advisor | Kept | They form the OPTIMIZE pillar |
| Settings and Privacy | Moved into the account area | Rarely used |

## 6. Complete Application Sitemap

| Area | Route | Screen | Phase |
|---|---|---|---|
| Public | `/` | Landing | 1 |
| | `/how-it-works` | Product explanation | 1 |
| | `/register`, `/login`, `/verify-email` | Account access | 1 |
| | `/forgot-password`, `/reset-password` | Password recovery | 1 |
| | `/privacy`, `/terms` | Legal information | 1 |
| Onboarding | `/welcome` | Choose cards (optional) | 1 |
| Predict | `/dashboard` | Dashboard | 1 |
| | `/smart-purchase` | Purchase form | 1 |
| | `/smart-purchase/history` | Past comparisons | 1 |
| | `/smart-purchase/[id]` | Results and explanation | 1 |
| Verify | `/purchases` | Purchase history | 2 |
| | `/purchases/new` | Record purchase | 2 |
| | `/purchases/[id]` | Purchase detail, actual rewards, report | 2 |
| | `/reward-verification` | Reward audit dashboard | 2 |
| | `/reward-valuation` | Point valuation | 1 |
| | `/receipts`, `/receipts/[id]` | Receipt upload and review | 4 |
| Optimize | `/portfolio-insights` | Insights | 3 |
| | `/card-advisor`, `/card-advisor/[id]` | Inbox and detail | 3 |
| Cards | `/cards`, `/cards/[slug]` | Selection and details | 1 |
| Account | `/settings` | Preferences, privacy, export, deletion | 1 |
| Admin | `/admin/login`, `/admin` | Separate login and overview | 1 |
| | `/admin/issuers`, `/admin/cards`, `/admin/cards/[id]` | Catalogue | 1 |
| | `/admin/rule-versions/[id]` | Rule editor, review, publish, history | 1 |
| | `/admin/sources`, `/admin/sources/[id]` | Documents and extraction review | 1 |
| | `/admin/review-queue` | Items waiting for a reviewer | 1 |
| | `/admin/offers` | Merchant offers | 1 |
| | `/admin/audit` | Audit log | 1 |

Diagram: [navigation sitemap](user-flow-diagrams.md#13-navigation-sitemap).

## 7. Main Navigation Structure

| Level | Desktop | Mobile |
|---|---|---|
| Primary | Left sidebar: Dashboard, Smart Purchase, Purchases, Verification, Point value, Insights, Advisor, My Cards | Bottom bar: Home, Compare, Purchases, Verify, More |
| Global action | **Compare a purchase** button at the top of the sidebar | Centre item of the bottom bar |
| Secondary | Settings and Log out at the foot of the sidebar | Inside More |
| Breadcrumbs | On nested pages only: results, card details, purchase detail, recommendation, admin rule version | Back link |

**Fastest path for a returning user:** the session lasts 14 days, so opening CardMetric lands on the dashboard with the merchant and amount fields already on screen. Merchant → amount → **Compare cards** is three interactions, with all held cards preselected and today's date filled in.

**Page relationships:** results → record purchase → purchase detail → verification → insights. Every detail page links back to the comparison that produced it.

**Transitions:** after login the user returns to the page they first asked for. After recording, the purchase detail opens. After removing something, the list opens with a confirmation message.

## 8. Overall User Journey

1. Land → understand the three pillars → create an account → verify the email.
2. Choose cards (or skip) → dashboard.
3. Compare a purchase → read the explanation → pay independently.
4. Record the purchase → expected rewards are frozen.
5. When rewards post, enter them → read the report.
6. Over weeks, insights and the advisor improve from recorded purchases.

Diagram: [overall journey](user-flow-diagrams.md#1-overall-application-journey).

## 9. First-Time User Onboarding

| Step | User sees and does | System response | Skippable |
|---|---|---|---|
| 1 | Landing page, clicks **Create account** | Opens registration | n/a |
| 2 | Enters name, email, password; ticks 18+ and the privacy notice | Validates, creates an unverified account, sends a link | No |
| 3 | "Check your email" | Link valid for 24 hours; can be requested again | No |
| 4 | Opens the link | Email verified, offers **Log in** | No |
| 5 | Logs in | Session starts | No |
| 6 | "Which cards do you hold?" with search | Adds cards in one tap | **Yes** |
| 7 | Dashboard with the purchase form | First comparison | n/a |

There is no product tour. Nickname, statement day, spending profile and preferences are asked only where they matter. Diagram: [onboarding](user-flow-diagrams.md#2-first-time-onboarding).

---

## 10. Detailed Flow for Each of the 10 Features

### 10.1 Personalized Card Selection

1. User opens **My Cards**. Held cards are listed first, the catalogue below.
2. Types a bank or card name, or chooses a bank. The list filters as they type.
3. Opens a card. Sees reward rates, caps, exclusions, redemption values, annual fee, source, last verified date.
4. Clicks **Add card**. A small dialog offers an optional nickname and statement day.
5. Server stores the variant. The card appears under "Your cards" and is preselected in Smart Purchase.
6. **Remove** asks for confirmation and explains that past purchases stay.

| Branch | Behaviour |
|---|---|
| No cards yet | Empty state: "Add a card to start comparing" |
| No search result | "No card matches. Check the spelling or clear the bank filter" |
| Card without published rules | Badge "Not verified yet". Can be added, is listed as unsupported in comparisons |
| Same card twice | "This card is already in your profile" |
| Wrong variant | Remove it and add the right one. Variants differ by network and name |

Diagram: [card selection](user-flow-diagrams.md#3-card-selection).

### 10.2 Smart Purchase Optimizer

1. User clicks **Compare a purchase**.
2. Enters product (optional), merchant, category (filled from the merchant), amount, date (today), how they shop (online or in store) and payment mode (full, or no-cost EMI with a tenure).
3. Optionally pastes a shopping link. CardMetric reads only the text of the link to recognise the merchant and suggest a product name. It never opens the page and never fetches a price.
4. Optionally opens **More details**: rewards already earned under a cap this month, or an offer the user can see at checkout.
5. Confirms which cards to compare. All held cards with verified rules are preselected.
6. Clicks **Compare cards**. An analysis screen lists what is being checked.
7. Results: three tabs (lowest effective cost, best immediate price, highest expected reward). Each row shows payable, cashback, points and their value, fees, effective cost, confidence.
8. If an unanswered fact would change the winner, a question sits above the results ("Do you have a ShopKart Plus membership?"). Answering recalculates as a new comparison.
9. Opens a card for the explanation (10.5).
10. Pays on the merchant's own site or in the store. CardMetric takes no part in the payment.
11. Clicks **I bought this** to record the purchase with the comparison attached.

| Branch | Behaviour |
|---|---|
| No cards held | Form is replaced by "Add at least one card first", with a link |
| One card | Comparison runs. Heading: "Only one card compared". No winner language |
| Link invalid or merchant unknown | Message beside the link field, manual entry continues |
| Price not known | The user types it. A price is never guessed |
| No eligible offer | "No verified offers for this merchant on this date" |
| Cap exhausted | Bonus is 0 or partial, and the row says why |
| Results nearly equal | Labelled "Practically equal" when the difference is under ₹100 or 0.1% of the price, whichever is larger |
| Eligibility unknown | Range shown, benefit left out of the expected figure, assumption listed |

Diagram: [optimizer](user-flow-diagrams.md#4-smart-purchase-optimizer).

### 10.3 Real Reward-Point Valuation Engine

1. Opened from a comparison ("What are these points worth?"), a card page or the menu. The card and points are pre-filled when known.
2. User selects a card and enters points.
3. Server loads redemption options from the current verified rules and works out: gross rate − (fee + GST) spread over a typical redemption of 5,000 points.
4. A comparison lists each option: rupee value, net rate per point, minimum points, monthly limit, restrictions, availability.
5. The **best realistic option** is highlighted. Limited or "up to" values are shown as such and never used as the default.
6. **How we calculated this** shows the arithmetic and the source.
7. The user can save a preferred style: Cashback only, Practical (default), Travel, or their own rupee value. Comparisons then use it.

Unsupported: suspended options are listed as unavailable. A card with no verified redemption data shows no number at all. Diagram: [valuation](user-flow-diagrams.md#5-reward-point-valuation).

### 10.4 Reward Leakage Detection

1. **Verification** lists purchases in four groups: needs your answer, overdue, awaiting, checked.
2. User opens a purchase and sees the original expectation, split into base and bonus, with the expected posting date.
3. Clicks **Enter actual rewards**: quantity, credit date, and a tick for "no refund or EMI conversion on this purchase".
4. Server compares, then re-runs the rules with one changed premise at a time (cap already used, bonus not applied, excluded category, gross amount, another refund method, and so on).
5. The report shows expected, actual, difference, status, likely reason, what was checked and what is still unknown.
6. If one fact would settle it, the report asks one question: Yes, No or Not sure.

| Status | Wording |
|---|---|
| Awaiting rewards | "Rewards are expected by {date}" |
| Matched | "You received what the card's terms say you should" |
| Explained difference | "The likely reason: {cause}" |
| Needs investigation | "Our reading of the published terms does not explain this difference. You may want to ask your bank", with text to copy |
| Insufficient information | "We need one more detail to check this" |
| Invalidated by refund or reversal | "This purchase was refunded, so rewards are not expected" |

CardMetric never states that a bank made an error. Diagram: [verification](user-flow-diagrams.md#7-reward-verification).

### 10.5 Explainable Recommendations

Not a chatbot. It is a panel inside the result.

1. Opening a result shows a short summary in plain language.
2. **How we calculated this** opens a receipt: price, discount, fees, payable, each reward rule, caps, point valuation, effective cost.
3. **Conditions checked** lists each condition as met, not met or unknown.
4. **Assumptions** lists what was taken for granted, with a way to correct it.
5. **Source** shows the rule version, effective date, last verified date and official link.

The numbers come from stored calculation steps. Wording comes from templates. If an optional language model is configured and the user has agreed, it may rephrase the summary; any text containing a number that is not in the calculation is discarded and the template is shown. Diagram: [explanations](user-flow-diagrams.md#8-explainable-recommendations).

### 10.6 Transaction-to-Reward Tracking

1. User clicks **I bought this** (pre-filled) or **Record purchase** (empty).
2. Confirms merchant, category, amount charged, date, payment mode and **the card actually used**.
3. Server stores the purchase, links the comparison, and saves two immutable predictions: what we said at recommendation time, and what the rules on the purchase date give.
4. If they differ (another card, another amount, changed rules), the detail page says why.
5. Status starts at **Awaiting rewards**.
6. The user can correct facts, add a refund or reversal, or delete the purchase. Corrections add a new prediction; earlier ones stay visible.

Diagram: [recording](user-flow-diagrams.md#6-transaction-recording).

### 10.7 Smart Card Portfolio Analysis

1. User opens **Insights** and picks 3, 6 or 12 months.
2. Server groups recorded purchases by category and adds any declared monthly spending.
3. For each category it simulates every held card and shows the return, the best card held, and how often it was used.
4. Overlaps: categories where two cards give nearly the same return.
5. Missed opportunities: recorded purchases where another held card would have returned more.
6. A permanent notice states how many purchases the analysis is based on and that it is not the user's complete spending.

Below five recorded purchases and with no declared spending, the page shows "Not enough data yet" instead of conclusions. Diagram: [portfolio](user-flow-diagrams.md#9-portfolio-analysis).

### 10.8 Card Fit Advisor

1. User opens **Advisor**. The inbox shows past insights, newest first.
2. **Refresh analysis** runs a new one, at most once a week unless the spending data changed.
3. For each verified card not held: yearly rewards with the card added − yearly rewards now − annual fee with GST.
4. Only a net gain of at least ₹1,500 a year, or 0.5% of yearly spending if that is more, produces a suggestion, and only one at a time.
5. Otherwise the insight reads: "You already have sufficient cards. Another credit card may not provide meaningful additional benefits."
6. Detail shows the reason, category by category comparison, fee, conditions, data basis and official links.
7. **Save**, **Dismiss** (hidden for 90 days) or **Open official page**.

Diagram: [advisor](user-flow-diagrams.md#10-card-fit-advisor).

### 10.9 Verified Card Knowledge Base

See [section 14](#14-administrator-workflows).

### 10.10 Receipt Intelligence

1. User opens **Receipts** (from Purchases) and uploads a JPG, PNG, WebP or PDF up to 5 MB.
2. The file type is checked by content, not by name. Text is read on our own server.
3. The review screen shows suggested merchant, amount, date and description, each editable, beside a preview.
4. The user chooses the card used. It is **never** preselected, because a receipt does not prove which card was used.
5. **Confirm** creates the purchase as in 10.6 and deletes the uploaded file. **Discard** deletes everything.

If reading fails or the service is switched off, manual entry remains. Diagram: [receipts](user-flow-diagrams.md#11-receipt-intelligence).

---

## 11. Eight Complete End-to-End User Journeys

### Journey A: First-time user

| # | Screen | User action | System response | Next |
|---|---|---|---|---|
| 1 | Landing | Reads the example result, clicks **Create account** | n/a | Register |
| 2 | How it works (optional) | Reads the three pillars | n/a | Register |
| 3 | Register | Submits details and consent | Creates account, sends link | Check your email |
| 4 | Verify email | Opens link | Marks verified | Log in |
| 5 | Log in | Submits | Starts session | Welcome |
| 6 | Welcome | Adds three cards or skips | Saves variants | Dashboard |
| 7 | Dashboard | Enters merchant and amount | Runs the comparison | Results |

### Journey B: Returning user making a purchase

| # | Screen | User action | System response | Next |
|---|---|---|---|---|
| 1 | Log in (only if the session ended) | Submits | Session | Dashboard |
| 2 | Dashboard | Clicks **Compare a purchase** or uses the quick form | n/a | Smart Purchase |
| 3 | Smart Purchase | Enters ₹1,50,000 at a merchant | Suggests category | same |
| 4 | Smart Purchase | Keeps three cards selected, clicks **Compare cards** | Rules → offers → caps → valuation → ranking | Results |
| 5 | Results | Answers the membership question | New comparison linked to the first | Results |
| 6 | Results | Opens the top card | Loads the stored calculation | Explanation |
| 7 | Explanation | Checks conditions and source | n/a | Merchant's own site |
| 8 | Merchant | Pays | CardMetric is not involved | Results |
| 9 | Results | Clicks **I bought this** | Pre-fills the form | Record purchase |
| 10 | Record purchase | Confirms the card used | Saves purchase and prediction | Purchase detail |

### Journey C: Reward verification

| # | Screen | User action | System response | Next |
|---|---|---|---|---|
| 1 | Purchases | Opens a purchase | Shows expected 400 points and the posting date | Detail |
| 2 | Detail | Enters 250 points, credited 16 January, no refund | Tests the hypotheses | Report |
| 3 | Report | Reads "We need one more detail" | Asks about other partner spending that month | Report |
| 4a | Report | Yes | Explained difference: monthly cap reached | Detail |
| 4b | Report | No | Needs investigation, with a message to copy | Detail |

### Journey D: Reward point valuation

Results or menu → Point value → choose card → enter 1,000 points → server lists every option with net value → best realistic option highlighted → **How we calculated this** → optionally save the redemption style.

### Journey E: Portfolio analysis

Insights → choose 6 months → data-basis notice → category table → "Dining: 1.0% with your best card" → overlaps → missed opportunities → open one → its purchase detail.

### Journey F: Card Advisor

Advisor → newest insight → opens it → reason, category comparison, extra yearly rewards, fee, net gain → **Open official page**, **Save** or **Dismiss**. When nothing is worthwhile, the insight says so and shows the best candidate's numbers.

### Journey G: Receipt upload

Receipts → choose file → processing → review suggested fields → fix the amount → choose the card used → confirm → purchase detail with expected rewards.

### Journey H: Administrator rule update

| # | Role | Screen | Action | System response |
|---|---|---|---|---|
| 1 | Editor | Admin login | Logs in with an admin account | Separate session, 8 hours |
| 2 | Editor | Sources | Uploads an official PDF, or enters the URL and text | Stores checksum, extracts text |
| 3 | Editor | Source detail | Clicks **Extract candidate rules** | Proposes rules, checks each quote |
| 4 | Editor | Source detail | Accepts, corrects or rejects each | Creates citations |
| 5 | Editor | Card catalogue | Starts a new version, copying the current one | Draft |
| 6 | Editor | Rule version | Edits rates, caps, exclusions, redemptions; attaches citations | Validates the draft |
| 7 | Editor | Rule version | Submits | In review, locked |
| 8 | Reviewer | Review queue | Opens it, compares with the source and previous version | Difference view |
| 9 | Reviewer | Rule version | Approves or rejects with a reason | The author cannot approve |
| 10 | Reviewer | Rule version | Publishes with an effective date | Previous version closed, not changed |

---

## 12. Screen-by-Screen Specifications

Shared behaviour, so it is not repeated below:

- **Loading** uses skeletons in the shape of the final content. Buttons show a spinner and are disabled while a request runs.
- **Errors** show what happened, a **Try again** button and a reference id. Entered data is never lost.
- **An expired session** returns to login, then back to the same page.
- **Success** is confirmed by the new state on screen and a short message announced to screen readers.

### 12.1 Landing

**Feature:** Entry. **Purpose:** Explain the product and lead to registration.

1. **What the user sees:** Heading "Make every credit-card purchase count", one-line description, a sample comparison marked as an example, the three pillars, what we never ask for, buttons **Create account** and **Log in**.
2. **User actions:** Create account, log in, open How it works, privacy or terms.
3. **Input fields:** None.
4. **System response:** Navigation only.
5. **Backend interaction:** None.
6. **Next screen:** Register, Login or How it works.
7. **Alternative states:** A signed-in visitor sees **Open dashboard** instead.
8. **Loading state:** Static page, none.
9. **Error state:** Standard not-found page for bad links.
10. **Empty state:** Not applicable.
11. **Success state:** The user reaches registration.

### 12.2 How it works

**Feature:** Entry. **Purpose:** Show Predict, Verify and Optimize with one worked example.

1. **What the user sees:** Three sections with a small example each, a list of data we never ask for, **Create account**.
2. **User actions:** Read, create account.
3. **Input fields:** None.
4. **System response:** Navigation only.
5. **Backend interaction:** None.
6. **Next screen:** Register.
7. **Alternative states:** None.
8. **Loading state:** Static page, none.
9. **Error state:** Not applicable.
10. **Empty state:** Not applicable.
11. **Success state:** The user understands the loop.

### 12.3 Register

**Feature:** Authentication. **Purpose:** Create an account with the minimum data.

1. **What the user sees:** Name, email, password with a strength hint, 18+ tick box, privacy tick box, optional reminders tick box, **Create account**.
2. **User actions:** Submit, show or hide password, go to login.
3. **Input fields:** Name: required, 1–80. Email: required, valid address. Password: required, 10–128 characters, not a common password. 18+ and privacy: required. Errors: "Enter a valid email", "Use at least 10 characters", "You must accept the privacy notice".
4. **System response:** Creates an unverified account and sends a link. The same message appears if the email already exists, so accounts cannot be discovered.
5. **Backend interaction:** `POST /auth/register`: identity and consent records.
6. **Next screen:** Check your email.
7. **Alternative states:** Local development without a mail server shows the link on screen, clearly labelled.
8. **Loading state:** Button spinner.
9. **Error state:** Field errors inline, too many attempts asks to wait.
10. **Empty state:** Not applicable.
11. **Success state:** "Check your email".

### 12.4 Verify email

**Feature:** Authentication. **Purpose:** Confirm the address.

1. **What the user sees:** Result message and **Log in**, or **Send a new link**.
2. **User actions:** Log in, request a new link.
3. **Input fields:** Email, only when requesting a new link.
4. **System response:** Marks the account verified. Links work once and for 24 hours.
5. **Backend interaction:** `POST /auth/verify-email`, `POST /auth/resend-verification`.
6. **Next screen:** Login.
7. **Alternative states:** Already verified: goes straight to login.
8. **Loading state:** "Confirming your email".
9. **Error state:** "This link has expired or was already used".
10. **Empty state:** Link without a token: asks for the email.
11. **Success state:** "Email confirmed".

### 12.5 Log in

**Feature:** Authentication. **Purpose:** Start a session.

1. **What the user sees:** Email, password, **Log in**, links to registration and password reset.
2. **User actions:** Submit, reset password, register.
3. **Input fields:** Email and password: required. One generic error for any mismatch.
4. **System response:** Sets a secure session cookie for 14 days.
5. **Backend interaction:** `POST /auth/login`.
6. **Next screen:** Page first requested, Welcome when no card was ever added, otherwise Dashboard.
7. **Alternative states:** Unverified: offers a new link.
8. **Loading state:** Button spinner.
9. **Error state:** "Email or password is incorrect", or "Too many attempts, try again in a few minutes".
10. **Empty state:** Not applicable.
11. **Success state:** Dashboard opens.

### 12.6 Welcome

**Feature:** Personalized Card Selection. **Purpose:** Collect held cards quickly.

1. **What the user sees:** "Which cards do you hold?", search, tappable card rows, count selected, **Continue**, **Skip for now**, note that no card number is needed.
2. **User actions:** Search, select, continue, skip.
3. **Input fields:** Search: optional, up to 80 characters.
4. **System response:** Adds the selected variants.
5. **Backend interaction:** `GET /cards/catalog`, `POST /cards`.
6. **Next screen:** Dashboard.
7. **Alternative states:** Card without verified rules shows "Not verified yet".
8. **Loading state:** Row skeletons.
9. **Error state:** A card that fails to add stays selected with a message.
10. **Empty state:** "No card matches".
11. **Success state:** Dashboard lists the cards as compared.

### 12.7 Dashboard

**Feature:** Overview. **Purpose:** Start a decision and show what needs attention.

1. **What the user sees:** "What are you about to buy?" with merchant and amount, items to verify, recent comparisons, latest insight, held cards as small chips.
2. **User actions:** Compare, open an item, add cards.
3. **Input fields:** Merchant: required. Amount: required, ₹1 to ₹1,00,00,000.
4. **System response:** Quick form opens Smart Purchase with the values filled in.
5. **Backend interaction:** `GET /dashboard`.
6. **Next screen:** Smart Purchase, Purchase detail, Results, Insights.
7. **Alternative states:** No spending totals or balances are ever shown.
8. **Loading state:** Panel skeletons.
9. **Error state:** Each panel fails on its own; the form keeps working.
10. **Empty state:** New user: "Add a card" and "Your comparisons will appear here".
11. **Success state:** The user starts a comparison.

### 12.8 My Cards

**Feature:** Personalized Card Selection. **Purpose:** Tell the engine which variants are held.

1. **What the user sees:** "Your cards" list with nickname, verification badge, last verified date; catalogue with search and bank filter; demo cards marked **Demo**.
2. **User actions:** Search, filter, open details, add, edit nickname or statement day, remove.
3. **Input fields:** Nickname: optional, up to 40. Statement day: optional, 1–31, "Enter a day from 1 to 31".
4. **System response:** Adds, updates or removes and refreshes both lists.
5. **Backend interaction:** `GET /cards`, `GET /cards/catalog`, `POST`, `PATCH`, `DELETE /cards/{id}`.
6. **Next screen:** Card details, or stays.
7. **Alternative states:** Duplicate: "This card is already in your profile". Removal asks for confirmation.
8. **Loading state:** List skeletons.
9. **Error state:** Message with retry.
10. **Empty state:** "You have not added any cards" and "No card matches your search".
11. **Success state:** Card appears under Your cards with a message.

### 12.9 Card details

**Feature:** Personalized Card Selection, Verified Card Knowledge Base. **Purpose:** Show what the engine knows about a card.

1. **What the user sees:** Name, bank, network, badge, earning rates, caps, exclusions, redemption values, fees, terms we do not model, version history, sources, **Add card**.
2. **User actions:** Add or remove, open a source, value points, view earlier versions.
3. **Input fields:** None.
4. **System response:** Loads published rules only.
5. **Backend interaction:** `GET /cards/catalog/{slug}`.
6. **Next screen:** Point value, My Cards.
7. **Alternative states:** Not verified: explains that comparisons will skip this card.
8. **Loading state:** Section skeletons.
9. **Error state:** Unknown card: not-found page.
10. **Empty state:** No published version: no rates are shown.
11. **Success state:** Reader sees the verified date and source.

### 12.10 Smart Purchase

**Feature:** Smart Purchase Optimizer. **Purpose:** Capture one purchase.

1. **What the user sees:** Shopping link (optional), product, merchant with suggestions, category, amount, date, online or in store, payment mode, card chips, **More details** (cap usage, checkout offer), **Compare cards**.
2. **User actions:** Fill, choose cards, compare, clear.
3. **Input fields:** Merchant: required. Category: required, filled from the merchant. Amount: required, ₹1 to ₹1,00,00,000, two decimals, "Enter an amount greater than 0". Date: required, today by default, one year back to 90 days ahead. Payment mode: full by default. EMI tenure: 3, 6, 9 or 12 when EMI. Cards: 1 to 10, "Choose at least one card". Link: optional, must be a web address.
4. **System response:** Validates, shows the analysis screen, saves the comparison.
5. **Backend interaction:** `GET /merchants`, `POST /shopping-links/parse`, `POST /purchases/compare`.
6. **Next screen:** Comparison results.
7. **Alternative states:** Unknown merchant: continue with its name and a category. Checkout offer entered by the user is marked as such.
8. **Loading state:** Analysis screen listing rules, offers, caps, valuation, ranking.
9. **Error state:** Inline errors, or a banner with retry and the form kept.
10. **Empty state:** No cards: replaced by a prompt to add one.
11. **Success state:** Results open.

### 12.11 Comparison results

**Feature:** Smart Purchase Optimizer. **Purpose:** Give the decision.

1. **What the user sees:** Purchase summary, question banner, three ranking tabs, a row per card with payable, discount, cashback, points and value, fees, effective cost, range, confidence and assumptions, cards not ranked with reasons, disclaimer, **I bought this**.
2. **User actions:** Switch ranking, answer, open the explanation, value points, change the purchase, record it.
3. **Input fields:** Answers: Yes or No.
4. **System response:** Answering creates a new linked comparison.
5. **Backend interaction:** `GET /purchases/{id}`, `POST /purchases/{id}/answers`.
6. **Next screen:** Explanation, Record purchase, Point value.
7. **Alternative states:** One card: no winner language. Near tie: "Practically equal". No offers: stated.
8. **Loading state:** Row skeletons.
9. **Error state:** Not found, or retry.
10. **Empty state:** All cards unsupported: explains why and links to My Cards.
11. **Success state:** The top row is labelled with the ranking it wins.

### 12.12 Recommendation explanation

**Feature:** Explainable Recommendations. **Purpose:** Show why, in full.

1. **What the user sees:** Summary, receipt of steps, conditions met, not met or unknown, caps, exclusions, assumptions, alternatives considered, rule version, last verified date, official source.
2. **User actions:** Expand sections, open the source, close, record purchase.
3. **Input fields:** None.
4. **System response:** Loads the stored calculation, does not recompute.
5. **Backend interaction:** `GET /purchases/{id}/options/{optionId}/explanation`.
6. **Next screen:** Back to results, or Record purchase.
7. **Alternative states:** Unsupported card: only the reason.
8. **Loading state:** Receipt skeleton.
9. **Error state:** Results stay visible, panel offers retry.
10. **Empty state:** No rewards earned: states which rule excluded them.
11. **Success state:** Receipt total equals the result row.

### 12.13 Past comparisons

**Feature:** Smart Purchase Optimizer. **Purpose:** Return to earlier decisions.

1. **What the user sees:** List with date, product, merchant, amount, best card, recorded or not.
2. **User actions:** Open, load more, start a new one.
3. **Input fields:** None.
4. **System response:** Pages through history.
5. **Backend interaction:** `GET /purchases/history`.
6. **Next screen:** Comparison results.
7. **Alternative states:** None.
8. **Loading state:** Row skeletons.
9. **Error state:** Retry.
10. **Empty state:** "No comparisons yet" with **Compare a purchase**.
11. **Success state:** The stored result opens unchanged.

### 12.14 Reward point valuation

**Feature:** Real Reward-Point Valuation Engine. **Purpose:** Turn points into realistic rupees.

1. **What the user sees:** Card, points, redemption style, best realistic option, comparison of options, restrictions, calculation, source.
2. **User actions:** Calculate, change style, expand the calculation, save style.
3. **Input fields:** Card: required. Points: required, 1 to 1,00,00,000, "Enter how many points you have". Custom value: required for Custom, ₹0.01 to ₹10.
4. **System response:** Calculates all options.
5. **Backend interaction:** `POST /rewards/valuate`, `PUT /users/me/preferences`.
6. **Next screen:** Stays.
7. **Alternative states:** Below minimum: warning. Limited option: separate. Custom value above the documented maximum is lowered, and says so.
8. **Loading state:** Table skeleton.
9. **Error state:** Inline errors, retry.
10. **Empty state:** No verified options: "We have no verified redemption values for this card".
11. **Success state:** Best option highlighted with its net value.

### 12.15 Purchases

**Feature:** Transaction-to-Reward Tracking. **Purpose:** List recorded purchases with their verification state.

1. **What the user sees:** Date, merchant, card, amount, expected rewards, status; filters for card and status; **Record purchase**, **Upload receipt**.
2. **User actions:** Filter, open, record, upload.
3. **Input fields:** Filters: optional.
4. **System response:** Filters the list.
5. **Backend interaction:** `GET /transactions`.
6. **Next screen:** Purchase detail, Record purchase, Receipts.
7. **Alternative states:** No spending totals or budgets.
8. **Loading state:** Row skeletons.
9. **Error state:** Retry.
10. **Empty state:** "No purchases recorded yet".
11. **Success state:** New purchase is at the top.

### 12.16 Record purchase

**Feature:** Transaction-to-Reward Tracking. **Purpose:** Save what was really bought.

1. **What the user sees:** Merchant, category, amount charged, price before discount, date, online or in store, payment mode, card used, note, **Save purchase**.
2. **User actions:** Fill, save, cancel.
3. **Input fields:** Merchant, category, amount, date, card: required. Date: not in the future. Note: up to 500, rejects card numbers with "We never need card numbers".
4. **System response:** Saves, links the comparison, stores predictions.
5. **Backend interaction:** `POST /transactions`.
6. **Next screen:** Purchase detail.
7. **Alternative states:** Different card from the recommendation: allowed and explained afterwards. Double click saves once.
8. **Loading state:** Button spinner.
9. **Error state:** Inline errors, form kept.
10. **Empty state:** No cards: prompt to add one.
11. **Success state:** "Purchase saved" with expected rewards.

### 12.17 Purchase detail

**Feature:** Transaction-to-Reward Tracking, Reward Leakage Detection. **Purpose:** Hold everything about one purchase.

1. **What the user sees:** Facts, expected rewards by component with posting date and rule version, recommendation versus purchase notice, actual rewards, report, refunds, history of predictions.
2. **User actions:** Enter rewards, answer a question, add a refund, edit facts, delete.
3. **Input fields:** Refund: type, amount up to what remains, date. Edit: same rules as recording.
4. **System response:** Each change adds a prediction and re-runs verification.
5. **Backend interaction:** `GET`, `PATCH`, `DELETE /transactions/{id}`, `POST /transactions/{id}/adjustments`.
6. **Next screen:** Stays, or Purchases after deletion.
7. **Alternative states:** Fully refunded: rewards no longer expected. Rules changed after purchase: original kept.
8. **Loading state:** Section skeletons.
9. **Error state:** Not found, or retry.
10. **Empty state:** No actual rewards yet: prompt with the expected date.
11. **Success state:** Status label updates.

### 12.18 Actual reward entry

**Feature:** Reward Leakage Detection. **Purpose:** Capture what was credited.

1. **What the user sees:** Quantity in the card's own unit, credit date, tick for no refund or EMI conversion, optional MCC from the statement, **Check my rewards**.
2. **User actions:** Submit, cancel, delete an entry.
3. **Input fields:** Quantity: required, 0 to 10,00,000. Date: required, not before the purchase. MCC: optional, four digits.
4. **System response:** Stores the entry and reconciles.
5. **Backend interaction:** `POST /transactions/{id}/actual-rewards`.
6. **Next screen:** Reconciliation report on the same page.
7. **Alternative states:** Several entries add up. A reversal is entered as a negative number.
8. **Loading state:** "Checking caps, exclusions and rules".
9. **Error state:** Inline errors, entry kept.
10. **Empty state:** Not applicable.
11. **Success state:** Report appears.

### 12.19 Reconciliation report

**Feature:** Reward Leakage Detection. **Purpose:** Explain the difference honestly.

1. **What the user sees:** Status, expected, actual, difference, likely reason, what was checked, open question, message for the bank, source.
2. **User actions:** Answer, copy the message, correct an entry.
3. **Input fields:** Answer: Yes, No or Not sure.
4. **System response:** Re-runs with the new fact and keeps earlier reports.
5. **Backend interaction:** `POST /reconciliations/{id}/answers`.
6. **Next screen:** Stays.
7. **Alternative states:** See the six statuses in 10.4.
8. **Loading state:** Report skeleton.
9. **Error state:** Retry, earlier report stays.
10. **Empty state:** No actual rewards: awaiting.
11. **Success state:** New status with its reason.

### 12.20 Reward audit dashboard

**Feature:** Reward Leakage Detection. **Purpose:** Show what needs attention.

1. **What the user sees:** Counts and lists: needs your answer, needs investigation, overdue, awaiting, checked.
2. **User actions:** Open an item.
3. **Input fields:** None.
4. **System response:** Groups by latest status.
5. **Backend interaction:** `GET /reconciliations`.
6. **Next screen:** Purchase detail.
7. **Alternative states:** None.
8. **Loading state:** List skeletons.
9. **Error state:** Retry.
10. **Empty state:** "Nothing to verify yet" with **Record purchase**.
11. **Success state:** Item moves to Checked.

### 12.21 Portfolio insights

**Feature:** Smart Card Portfolio Analysis. **Purpose:** Show how well held cards fit spending.

1. **What the user sees:** Period selector, data-basis notice, category coverage, card usage, overlaps, missed opportunities, spending profile editor.
2. **User actions:** Change period, edit monthly spending, open a purchase.
3. **Input fields:** Monthly spend per category: optional, ₹0 to ₹1,00,00,000.
4. **System response:** Recalculates.
5. **Backend interaction:** `GET /portfolio/insights`, `GET /portfolio/spending-analysis`, `GET`/`PUT /portfolio/spend-profile`.
6. **Next screen:** Purchase detail, Advisor.
7. **Alternative states:** Few records: conclusions marked low confidence.
8. **Loading state:** Panel skeletons.
9. **Error state:** Retry.
10. **Empty state:** "Not enough data yet".
11. **Success state:** Updated table with its basis.

### 12.22 Card Advisor inbox

**Feature:** Card Fit Advisor. **Purpose:** Rare, useful suggestions.

1. **What the user sees:** Insights by date with title, net yearly value, confidence and state; **Refresh analysis**.
2. **User actions:** Open, refresh, dismiss, save.
3. **Input fields:** None.
4. **System response:** Runs the analysis or explains why it did not.
5. **Backend interaction:** `GET /advisor/recommendations`, `POST /advisor/analyze`.
6. **Next screen:** Recommendation detail.
7. **Alternative states:** "You already have sufficient cards".
8. **Loading state:** List skeletons.
9. **Error state:** Retry.
10. **Empty state:** "No insights yet".
11. **Success state:** New insight at the top.

### 12.23 Recommendation detail

**Feature:** Card Fit Advisor. **Purpose:** Justify one suggestion.

1. **What the user sees:** Reason, category comparison of existing and suggested card, extra rewards, fee with GST, net value, conditions, data basis, official links.
2. **User actions:** Save, dismiss with a reason, open the bank page.
3. **Input fields:** Dismiss reason: optional.
4. **System response:** Stores the choice.
5. **Backend interaction:** `GET /advisor/recommendations/{id}`, `POST …/feedback`.
6. **Next screen:** Inbox, or the bank site in a new tab.
7. **Alternative states:** No-change insight: shows why nothing qualified.
8. **Loading state:** Section skeletons.
9. **Error state:** Not found, or retry.
10. **Empty state:** Not applicable.
11. **Success state:** State changes to Saved or Dismissed.

### 12.24 Receipt upload

**Feature:** Receipt Intelligence. **Purpose:** Start from a receipt.

1. **What the user sees:** Drop area, accepted types and size, privacy note, earlier unconfirmed receipts.
2. **User actions:** Choose a file, open or discard a draft.
3. **Input fields:** File: required, JPG, PNG, WebP or PDF, up to 5 MB.
4. **System response:** Checks content, reads text.
5. **Backend interaction:** `GET /receipts`, `POST /receipts/upload`.
6. **Next screen:** Receipt review.
7. **Alternative states:** Reading switched off: link to manual entry.
8. **Loading state:** "Reading your receipt".
9. **Error state:** "This file type is not supported", "File is larger than 5 MB".
10. **Empty state:** "No receipts waiting".
11. **Success state:** Review opens.

### 12.25 Receipt review

**Feature:** Receipt Intelligence. **Purpose:** Let the user confirm every value.

1. **What the user sees:** Preview, editable merchant, category, amount, date, description, card used with nothing selected, **Confirm purchase**, **Discard**.
2. **User actions:** Edit, choose card, confirm, discard.
3. **Input fields:** Same as Record purchase. Card: required, "Choose the card you paid with".
4. **System response:** Creates the purchase and deletes the file.
5. **Backend interaction:** `GET /receipts/{id}`, `GET /receipts/{id}/picture`, `POST /receipts/{id}/confirm`, `DELETE /receipts/{id}`.
6. **Next screen:** Purchase detail.
7. **Alternative states:** Unreadable: empty fields with an explanation.
8. **Loading state:** Preview skeleton.
9. **Error state:** Inline errors.
10. **Empty state:** Already confirmed: link to the purchase.
11. **Success state:** Purchase detail opens.

### 12.26 Settings and privacy

**Feature:** Account. **Purpose:** Control preferences and data.

1. **What the user sees:** Profile, facts that affect rewards (memberships), redemption style, consents, password, download my data, delete account.
2. **User actions:** Edit, download, delete.
3. **Input fields:** Password: required for deletion and password change.
4. **System response:** Saves each section separately; deletion removes all personal records at once.
5. **Backend interaction:** `/users/me` endpoints, `GET /users/me/export` for the download.
6. **Next screen:** Stays, or Landing after deletion.
7. **Alternative states:** Optional consents can be withdrawn at any time.
8. **Loading state:** Section skeletons.
9. **Error state:** Inline errors.
10. **Empty state:** Not applicable.
11. **Success state:** "Saved", or "Your account was deleted".

### 12.27 Admin login

**Feature:** Verified Card Knowledge Base. **Purpose:** Keep staff access separate.

1. **What the user sees:** Email, password, notice that this is an internal area.
2. **User actions:** Log in.
3. **Input fields:** Both required.
4. **System response:** Starts an 8-hour admin session, separate from user sessions.
5. **Backend interaction:** `POST /admin/auth/login`.
6. **Next screen:** Admin overview.
7. **Alternative states:** A normal user account is never accepted.
8. **Loading state:** Button spinner.
9. **Error state:** One generic error.
10. **Empty state:** Not applicable.
11. **Success state:** Overview opens.

### 12.28 Admin overview

**Feature:** Verified Card Knowledge Base. **Purpose:** Show work to do.

1. **What the user sees:** Drafts, waiting for review, stale versions, cards without rules, recent audit events.
2. **User actions:** Open an item.
3. **Input fields:** None.
4. **System response:** None.
5. **Backend interaction:** `GET /admin/overview`.
6. **Next screen:** Any admin screen.
7. **Alternative states:** None.
8. **Loading state:** Skeletons.
9. **Error state:** Retry.
10. **Empty state:** "Nothing waiting".
11. **Success state:** Counts go down.

### 12.29 Issuers and card catalogue

**Feature:** Verified Card Knowledge Base. **Purpose:** Manage banks and card products.

1. **What the user sees:** Issuer list, card table with status and current version, **Add issuer**, **Add card**, **New version**.
2. **User actions:** Create, open, start a version from the current one.
3. **Input fields:** Issuer: name and short code. Card: issuer, name, network, reward unit, official URL (required, https).
4. **System response:** Creates the record and an audit entry.
5. **Backend interaction:** `/admin/issuers`, `/admin/cards`.
6. **Next screen:** Card or rule version.
7. **Alternative states:** Duplicate: "This card already exists".
8. **Loading state:** Table skeleton.
9. **Error state:** Inline errors.
10. **Empty state:** "No cards yet".
11. **Success state:** New row.

### 12.30 Source document and extraction

**Feature:** Verified Card Knowledge Base. **Purpose:** Turn a document into reviewed candidates.

1. **What the user sees:** Document facts, extracted text, candidates with quote, page and check results, **Accept**, **Correct**, **Reject**.
2. **User actions:** Upload or paste, extract, review.
3. **Input fields:** File: PDF or text up to 10 MB. URL: required, official https address.
4. **System response:** Extracts text, proposes candidates, verifies quotes.
5. **Backend interaction:** `/admin/sources`, `/admin/sources/{id}/extract`, `/admin/candidates/{id}`.
6. **Next screen:** Rule version.
7. **Alternative states:** Quote not found: flagged red, cannot be accepted without correction.
8. **Loading state:** "Reading document".
9. **Error state:** No text layer: enter rules by hand.
10. **Empty state:** No candidates: "Nothing recognised".
11. **Success state:** Accepted candidates have a citation.

### 12.31 Rule version

**Feature:** Verified Card Knowledge Base. **Purpose:** Draft, review and publish one version.

1. **What the user sees:** Status, author, validity, rules, caps, exclusions, fees, redemptions, unmodelled terms, citations, difference from the previous version, problems, history.
2. **User actions:** Edit draft, submit, approve, reject, publish, start a correction, mark re-verified.
3. **Input fields:** Typed fields. Effective date: required to publish. Rejection reason: required.
4. **System response:** Validates, moves state, writes the audit log.
5. **Backend interaction:** `/admin/rule-versions/{id}` and its actions.
6. **Next screen:** Review queue or card.
7. **Alternative states:** Published versions are read-only.
8. **Loading state:** Section skeletons.
9. **Error state:** Lists every problem with its location.
10. **Empty state:** Empty draft: add the first rule.
11. **Success state:** Status becomes Published, previous version shows its end date.

### 12.32 Review queue, offers and audit log

**Feature:** Verified Card Knowledge Base. **Purpose:** Second-person control and traceability.

1. **What the user sees:** Versions and offers waiting; offer editor with dates, conditions, stacking and source; audit entries with actor, action, time.
2. **User actions:** Open, approve, reject, publish or withdraw an offer, filter the log.
3. **Input fields:** Offer: merchant, title, type, value, start and end date, source.
4. **System response:** Same maker-checker rule as card rules.
5. **Backend interaction:** `/admin/review-queue`, `/admin/offers`, `/admin/audit-logs`.
6. **Next screen:** Rule version or offer.
7. **Alternative states:** Own items cannot be approved.
8. **Loading state:** Table skeletons.
9. **Error state:** Retry.
10. **Empty state:** "Nothing waiting for review".
11. **Success state:** Item leaves the queue.

---

## 13. Mermaid User-Flow Diagrams

All thirteen diagrams are in [user-flow-diagrams.md](user-flow-diagrams.md): overall journey, onboarding, card selection, optimizer, valuation, recording, verification, explanations, portfolio, advisor, receipts, admin and sitemap. The core loop:

```mermaid
flowchart LR
    A[Compare a purchase] --> B[Understand why] --> C[Pay at the merchant] --> D[Record purchase]
    D --> E[Enter actual rewards] --> F{Match?}
    F -->|Yes| G[Matched]
    F -->|No| H[Reason, question or message for the bank]
    G --> I[Insights and advisor]
    H --> I --> A
```

## 14. Administrator Workflows

The admin area has its own login page, accounts, session cookie and API prefix. A user session never opens it.

| Role | Can | Cannot |
|---|---|---|
| Editor | Manage issuers, cards, sources, drafts and offers; submit | Approve or publish |
| Reviewer | Approve, reject, publish, re-verify, read the audit log | Approve anything they wrote |
| Superadmin | Both, still never their own work | Skip the two-person rule |

**Rule version states:** Draft → In review → Approved → Published → Superseded. Rejected versions return to Draft with a reason.

**Publishing is blocked when** a rule, cap, fee or redemption has no citation; a quote was not found in its source and has no reviewer note; a test calculation fails; or the dates overlap another published version.

**Two kinds of change**

| Situation | What happens |
|---|---|
| The bank changes its terms from a date | New version from that date. The old one is closed the same day and still governs earlier purchases |
| We made a mistake | Correction version for the same dates. The old one is marked superseded; past predictions keep their original numbers and show a corrected one beside them |

**AI and automation** only propose. Nothing extracted is used in a calculation until a second person has approved it. Diagram: [admin workflow](user-flow-diagrams.md#12-admin-card-knowledge-base).

## 15. Empty, Loading, Error and Success States

| Screen | Empty | Loading | Error | Success |
|---|---|---|---|---|
| Dashboard | Prompt to add a card, first-comparison hint | Panel skeletons | Per panel, form stays usable | Panels filled |
| My Cards | "You have not added any cards" | List skeleton | Retry | "Card added" |
| Smart Purchase | "Add at least one card first" | Analysis screen | Form kept, retry | Results |
| Results | All cards unsupported, with reasons | Row skeletons | Retry | Labelled winners |
| Point value | "No verified redemption values" | Table skeleton | Inline or retry | Best option highlighted |
| Purchases | "No purchases recorded yet" | Row skeletons | Retry | "Purchase saved" |
| Verification | "Nothing to verify yet" | List skeleton | Retry | Item moves to Checked |
| Insights | "Not enough data yet" | Panel skeletons | Retry | Table with data basis |
| Advisor | "No insights yet" | List skeleton | Retry | New insight |
| Receipts | "No receipts waiting" | "Reading your receipt" | Unsupported, too large, unreadable | Purchase created |
| Admin queue | "Nothing waiting for review" | Table skeleton | List of problems | Published |

## 16. Edge Cases and Failure Flows

| # | Trigger | User sees | Application does | User can | Next |
|---|---|---|---|---|---|
| 1 | User has no cards | "Add at least one card first" | Hides the comparison button | Add a card | My Cards, then back |
| 2 | Adds an unsupported card | Badge "Not verified yet" | Stores it, skips it in calculations | Keep or remove it | Works automatically once rules are published |
| 3 | Wrong card variant | Different rates from expected on card details | Nothing is guessed | Remove, add the right variant | New comparisons use it |
| 4 | No eligible card | "None of your cards earns rewards on this purchase" with reasons | Ranks by price only | Choose the card without a fee | Record if wanted |
| 5 | Merchant not recognised | "We don't know this merchant" | Uses the name and chosen category, merchant bonuses stay unknown | Pick a category | Results with lower confidence |
| 6 | Invalid product link | "This doesn't look like a web address" | Ignores the link | Enter details manually | Form continues |
| 7 | Price not available | Amount stays empty with a hint | Never fetches or guesses a price | Type the amount | Form continues |
| 8 | Merchant offer expired | Offer absent; past date shows it as expired | Checks validity on the purchase date | Compare another date | Results without the offer |
| 9 | Two cards nearly identical | "Practically equal" | Shares the top label | Choose either | Record |
| 10 | Offers cannot be combined | "These offers are not confirmed to combine" | Evaluates each set separately | Open alternatives | Best single offer ranked |
| 11 | Monthly cap exhausted | "This month's bonus cap is used up" | Gives base rewards only | Use another card, correct the usage | Re-ranked |
| 12 | Eligibility cannot be verified | A range and an assumption | Leaves the benefit out of the expected figure | Answer the question if there is one | Recalculated |
| 13 | User changes the amount | Form with the previous values | Creates a new comparison, keeps the old | Compare again | New results |
| 14 | Buys with a different card | "You used another card than recommended" | Predicts for the card used | Nothing required | Awaiting rewards |
| 15 | Wrong transaction details | **Edit** on the purchase | Adds a new prediction, keeps history | Correct the facts | Verification re-runs |
| 16 | Actual rewards not arrived | "Expected by {date}", later "Not recorded yet" | Keeps status, marks overdue | Enter them later | Awaiting |
| 17 | Actual lower than predicted | Report with reason or question | Tests hypotheses | Answer, or copy the message for the bank | Explained or needs investigation |
| 18 | Wrong actual reward entered | Entry with **Delete** | Removes it and re-runs | Enter again | New report |
| 19 | Purchase refunded | "Refunded, rewards not expected" | Full: invalidates. Partial: lowers the expectation | Enter any reversal | Re-verified |
| 20 | Purchase reversed | As above, labelled reversal | Invalidates the prediction | Nothing required | Closed |
| 21 | Rules change after purchase | "Rules changed later. Your purchase uses the rules of its date" | Uses the version valid on the date | View both versions | Unchanged expectation |
| 22 | Historical calculation cannot be reproduced | "We can't reproduce this calculation", with the stored result | Keeps the stored numbers, logs the mismatch | Rely on the stored receipt | Status unchanged |
| 23 | Receipt text cannot be read | "We couldn't read this receipt" | Opens empty fields | Type the details or upload again | Record purchase |
| 24 | Unsupported file | "This file type is not supported" | Rejects before storing | Choose another file | Upload |
| 25 | No useful new card | "You already have sufficient cards" | Shows the best candidate's numbers | Nothing required | Re-checked later |
| 26 | Incomplete spending history | "Based on {n} recorded purchases, not all your spending" | Lowers confidence, or withholds conclusions | Record more, declare monthly spend | Better analysis |
| 27 | Card source outdated | "Last verified {n} days ago" and lower confidence | Flags the version to administrators after 90 days | Open the official source | Badge clears after re-verification |

## 17. MVP User Flow

**Phase 1, core:** register → verify → log in → choose cards → compare → explanation → point value. Pages: public pages, Welcome, Dashboard, My Cards, Card details, Smart Purchase, Results, Past comparisons, Point value, Settings, all admin pages.

**Phase 2, verification:** record purchase → expected rewards → actual rewards → report → question. Pages: Purchases, Record purchase, Purchase detail, Verification.

Phases 1 and 2 together prove the product: a prediction that can be checked.

## 18. Future Feature User Flows

| Phase | Adds | Pages | Depends on |
|---|---|---|---|
| 3 Personalization | Portfolio analysis, spending profile, Card Advisor | Insights, Advisor, Recommendation detail | Recorded purchases |
| 4 Advanced | Receipt reading, shopping-link recognition, more merchants and offers | Receipts, Receipt review, link field | Optional text-recognition package |
| Not built | Reading offers or prices from merchant sites, account aggregation, email or SMS import, mobile apps | None | Permissions, authorisation, security and legal review |

Anything not built is not shown as available. When receipt reading is switched off, the upload page says so and links to manual entry.

## 19. UX Design Recommendations

1. Start with the purchase, not the cards. No card images.
2. Always show payable, rewards, fees and effective cost separately. Never one "you save" number.
3. Say "worth about", not "you get". Say "expected" until the user confirms it.
4. Put a question on screen only when its answer changes the winner.
5. Use colour together with words and icons for status.
6. Show rupees in Indian grouping (₹1,45,000), with aligned digits in tables.
7. One main button per screen. On mobile it stays within thumb reach.
8. Keep the explanation one tap away and readable without financial vocabulary.
9. Mark demo data on every card, merchant and offer that is fictional.
10. Never create urgency and never encourage spending to earn rewards.
11. Meet WCAG 2.2 AA: keyboard access, visible focus, 4.5:1 contrast, labels on every field.

## 20. Final Recommended User Experience

A returning user opens CardMetric on a phone at checkout, types a merchant and an amount, and sees within seconds which card costs least, with the reason in one sentence. One tap records the purchase. Weeks later CardMetric shows what to expect; the user types what arrived and learns whether it matches, why it differs, or what to ask the bank. Over months, the same records show which card to use for what, and whether a new one is worth its fee.

### Ambiguities resolved

| Question | Default chosen |
|---|---|
| Must email be verified before use? | Yes. Without a mail server in local development the link is shown on screen |
| Can a visitor compare without an account? | Not in this version. The landing page shows a labelled example |
| Is EMI part of the MVP? | No-cost EMI is supported where a card has verified EMI terms |
| Who can publish? | A reviewer who did not write the version |
| How is the weekly insight produced? | On demand from the inbox, at most weekly unless data changes |
| Are real bank cards included? | They are listed without rules until an administrator verifies official documents. All working examples are fictional and marked Demo |

### Quality check

All ten features have flows; the optimizer is the first element of the dashboard; valuation is linked from results; every prediction can be attached to a purchase; verification uses the original prediction and the rules of the purchase date; the advisor uses recorded and declared spending only; receipts never decide the card; no bank or email access is required; admin is separate; phases are marked throughout.
