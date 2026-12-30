# Calculation Engine

How CardMetric works out every number it shows. This describes the code in `backend/app/engines/`. The reasoning behind the design is in [Part 7](architecture/07-purchase-optimization.md), [Part 8](architecture/08-reward-valuation.md) and [Part 9](architecture/09-reward-reconciliation.md).

## 1. Ground rules

1. **Decimal only.** Python `Decimal`, PostgreSQL `NUMERIC`, decimal strings in JSON. The web app never adds or multiplies money.
2. **Pure functions.** The engines use no clock, database, network or randomness. Import rules checked in CI enforce this. The same input always gives the same output.
3. **Rules are data.** Card terms are typed records checked by Pydantic (`engines/rules/models.py`). Nothing stored in the database is executed.
4. **Only published rules count.** A version enters a calculation only after a second person approved it and its hand-worked examples passed.
5. **Unknown stays unknown.** A missing fact is never treated as true or false without telling the user.
6. **Every figure has a step.** Each step carries the rule and, when there is one, the quoted sentence from the source document.
7. **No commercial input.** No engine accepts a commission, a sponsor or a priority for a bank.

| Package | Purpose |
|---|---|
| `rules` | The rule language, checks before publication, plain-language descriptions |
| `purchase` | One purchase on one card, comparison of cards, rankings, questions, explanation |
| `valuation` | Rupee value of points |
| `reconciliation` | Expected rewards of a recorded purchase, comparison with what arrived |
| `portfolio` | A year of spending replayed on a set of cards, card fit advice |

## 2. Rule language

An earning rule gives `rate` units for each `rate_basis_amount` rupees.

| Bank wording | Unit | Rate | Basis |
|---|---|---|---|
| 5 points per ₹200 | `POINTS` | 5 | 200 |
| 10% cashback | `CASHBACK_INR` | 10 | 100 |
| 1% as store balance | `MERCHANT_BALANCE_INR` | 1 | 100 |

| Field | Meaning |
|---|---|
| `rate_semantics` | `TOTAL`: rules of one `exclusive_group` compete, highest priority first. `INCREMENTAL`: added to the others |
| `rounding_method` | `FLOOR_BLOCKS` (whole blocks of ₹200), `PRO_RATA_FLOOR`, `PRO_RATA_HALF_UP`, `PRO_RATA_2DP_DOWN` |
| `reward_base` | `CHARGED_AMOUNT` (after an instant discount) or `PRE_DISCOUNT_AMOUNT` |
| `min_txn_amount`, `per_txn_cap` | Smallest rewarded purchase, most one purchase can earn |
| `cap_key` | A shared limit in rewards or in rupees spent, per calendar month, statement cycle, quarter or year |
| `posting_lag_days` | How long the reward normally takes to arrive |
| `refund_method` | `RECOMPUTE_NET`, `PRO_RATA` or `FULL_REVERSAL` |
| `conditions` | All must hold |

Conditions cover merchant list, MCC list, category, channel, transaction type, payment mode, amount, date, weekday, a fact about the user, issuer, card, network and EMI tenure. Each can be negated.

A version also holds exclusions, fees, redemption options, terms that could not be modelled (always shown to the user) and test cases.

## 3. Unknown facts: three-valued logic

A condition is `TRUE`, `FALSE` or `UNKNOWN`. All conditions of a rule combine like this: any `FALSE` gives `FALSE`; otherwise any `UNKNOWN` gives `UNKNOWN`; otherwise `TRUE`.

Every option is calculated three times:

| Mode | Unknown benefit | Unknown exclusion or fee | Unconfirmed limit usage | Offer that may already be used |
|---|---|---|---|---|
| `EXPECTED` (shown) | left out | applied | recorded purchases count as used | counted as unused, stated as an assumption |
| `WORST` | left out | applied | limit counted as used up | counted as used |
| `BEST` | counted | not applied | recorded purchases count as used | counted as unused |

The shop's MCC is unknown before payment, so evidence has a confidence. `EXPECTED` trusts confirmed and likely codes. `WORST` and `BEST` also consider possible ones. If the codes disagree about a rule, the condition is `UNKNOWN`.

## 4. One purchase on one card

`engines/purchase/evaluate.py`, in this order:

1. **Price.**
2. **Instant offers** reduce the price. `benefit = min(flat value or percentage, maximum benefit, amount)`.
3. **Card fees** charged with the payment, such as a wallet-load fee, plus GST.
4. **You pay** = price − instant discounts + fees.
5. **EMI cost**, when chosen (section 5).
6. **Exclusions** remove some or all earning rules.
7. **Earning rules**, by priority. Limits reduce what is granted. In a `TOTAL` group, the part of the amount above a used-up limit goes to the next rule of the group.
8. **Cashback offers credited later.**
9. **Point value** by the user's redemption style (section 7).
10. **Effective cost** = you pay + EMI cost − value of all rewards.

An offer can also cancel the card's own rewards, or keep them on the full price. That is a property of the offer, taken from its terms.

### Worked example

₹65,000 online at GadgetHub on 30 December 2026 with the fictional Voyager Gold card. 500 bonus points of this month were already used.

| Step | Working | Result |
|---|---|---|
| Price, You pay | no offer, no fee | ₹65,000.00 |
| Base points | 65,000 ÷ 200 = 325 blocks × 5 | 1,625 points |
| Partner bonus | 325 × 20 = 6,500, limit 5,000 − 500 used | 4,500 points |
| Points | 1,625 + 4,500 | 6,125 points |
| Value per point as voucher | ₹0.35 − redemption fee ₹99 × 1.18 ÷ 5,000 = 0.35 − 0.023364 | ₹0.326636 |
| Value | 6,125 × 0.326636 | ₹2,000.65 |
| **Effective cost** | 65,000 − 2,000.65 | **₹62,999.35** |
| Worst case | bonus limit already reached: 1,625 points | ₹64,469.22 |

ClickMax gives ₹64,187.50 and ShopBack ₹64,350.00 for the same purchase. If the bonus limit is already reached, ClickMax wins, so the app asks that one question.

## 5. EMI

Interest is worked out month by month on the reducing balance and rounded to paise in each month. The bank charges GST on interest even when the shop covers the interest.

| | No-cost EMI | Standard EMI |
|---|---|---|
| Interest | covered by the shop as a discount | added |
| GST on interest | added | added |
| Processing fee + GST | added | added |

The app offers no-cost EMI. The engine also supports standard EMI, which the forms do not offer yet. A card without verified EMI terms is shown as not available for EMI, not guessed.

## 6. Comparing cards

1. **Options.** For each card: no offer, and each largest set of offers that may be combined. Two offers are combined only when an administrator confirmed that pair. Otherwise they are separate options, with a note.
2. **Pruning.** An option is dropped when another option of the same card is at least as good in every figure and mode, and better in one.
3. **Three rankings.** They are never merged into one score.

| Ranking | Sorted by | Ties |
|---|---|---|
| Pay the least now | amount payable | confidence, worst case |
| Highest rewards | reward value | confidence, worst case |
| Lowest effective cost | effective cost | confidence, worst case, amount payable |

4. **Practically equal** when the first two differ by less than ₹100 or 0.1% of the price, whichever is larger.
5. **Questions.** Each unknown is answered with yes and with no. Only a question that changes the lowest effective cost winner is asked, up to six.

| Confidence | When |
|---|---|
| `LOW` | terms last checked over 90 days ago, no way to redeem the points, or an unknown MCC moves the result by more than a tenth of the benefit |
| `MEDIUM` | any range, a term that may lower the reward, an offer only the user told us about, or an uncertain point value |
| `HIGH` | otherwise |

Cards without verified terms are listed as not compared, with the reason. They never appear in a ranking.

## 7. Value of points

`net value per point = gross value − redemption fee including GST ÷ max(minimum points, 5,000)`

For airline and hotel transfers, gross value = estimated value of one partner unit ÷ points needed for it, and it is labelled as an estimate.

| Style | Channels considered | Choice |
|---|---|---|
| Conservative | statement credit | lowest value |
| Practical (default) | statement credit, catalogue, vouchers | highest available |
| Travel | also travel portal and transfers | highest available |
| Custom | the user's own value | never above the best documented value |

The highest advertised value is never the default. Options that are limited or suspended are not chosen. A monthly redemption limit moves the remaining points to the next best option. The lowest and highest values are shown next to the chosen one.

## 8. Recorded purchases and verification

Saving a purchase stores a **prediction** with the rule version of the purchase date. It is never changed. An edit, refund or answer adds a new prediction.

When rewards arrive, `engines/reconciliation/reconcile.py` works in this order:

1. Nothing recorded yet: `AWAITING_REWARDS`.
2. Received equals expected, within 1 unit per earning rule: `MATCHED`.
3. The missing part can still arrive in time: `AWAITING_REWARDS`.
4. Otherwise the calculation is repeated with one assumption changed at a time: limit partly used, better rate not applied or applied, an unknown fact, an excluded payment type, conversion to EMI, other rounding, other reward base, other refund handling, newer rules, another version of the card.
5. A reason that gives the received figure is reported by how much we know:

| Result | Status |
|---|---|
| The user confirmed the reason, or it fits but nobody can check it (marked probable) | `EXPLAINED_DIFFERENCE` |
| A question can settle it, or facts are missing | `INSUFFICIENT_INFORMATION` |
| Nothing explains it, or more arrived than the terms give | `NEEDS_INVESTIGATION` |
| The purchase was fully refunded | `INVALIDATED_BY_REFUND` |

No status says that a bank made a mistake. The suggested message to the bank only asks how the rewards were calculated.

## 9. Insights and card advice

`engines/portfolio` replays twelve months of spending in order, with the calculation of section 4. Limits fill up and reset as they would on the real card.

- **Spending** comes from recorded purchases. Amounts the user declared per month fill only what was not recorded.
- **Net gain of one more card** = best result with the card − best result without it − its yearly and joining fees with GST. A fee waiver counts only when the spending moved to the card reaches the waiver amount. Rewards lost on current cards are therefore already subtracted.
- A card is suggested only when the net gain is at least ₹1,500 **and** 0.5% of yearly spending. Otherwise the answer is that the current cards are enough.
- With fewer than five recorded purchases and no declared spending, no conclusion is shown.
- When a held card has no verified terms, no new card is suggested, because the comparison would be unfair.

## 10. Reproducing a result

Each comparison and prediction stores a trace: all inputs, rule version ids, engine version and a SHA-256 hash. The table refuses updates. `test_properties.py` checks with generated inputs that results are repeatable and consistent.

A change that can alter a result must raise `ENGINE_VERSION`. Stored results keep the version they were made with.

## 11. Known simplifications

- Combined offers use the order of their ids when more than one instant discount applies.
- Statement-cycle limits need the statement day. Without it, calendar months are used.
- Cards that pay in more than one unit are verified in the unit of their first earning rule.
- Lounge visits, insurance and milestone vouchers are described as terms, not valued in rupees.
- Interest on unpaid bills is outside the product: all figures assume that the bill is paid in full.
