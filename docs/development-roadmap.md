# Development Roadmap

What is finished and what comes next. The original plan with staffing and dates is in [Part 16](architecture/16-roadmap.md).

## 1. Finished

| Phase | Contents |
|---|---|
| 1. Foundation | Registration, email confirmation, password reset, sessions, settings, consent, database, app shell |
| 2. Card knowledge | Catalogue, own cards, rule language, versions with sources, two-person review, audit log, admin area |
| 3. Smart Purchase | Comparison, three rankings, offers, no-cost EMI, limits, unknown facts, point value, explanations |
| 4. Verification | Recorded purchases, expected rewards, refunds, received rewards, six statuses, reminders |
| 5. Insights and advice | Coverage per category, overlaps, missed value, fees, card fit advisor that can say "no new card needed" |
| 6. Receipts and data | Receipt reading, shopping links, data download |

## 2. Needed before a public launch

The software works with fictional cards. These points need people, not only code.

| # | Work | Done when |
|---|---|---|
| 1 | **Real card terms.** Enter 10 to 15 popular cards from the banks' own documents | Each has sources, at least 8 hand-worked examples, and a second reviewer |
| 2 | **Real offers.** Decide who checks and enters them, and how often | Every live offer has a source and an end date |
| 3 | **Keeping terms current.** Check each card at least every 90 days | The admin overview shows no outdated card |
| 4 | **Legal review** of notice, terms, retention and claims | Written approval |
| 5 | **Operations.** Hosting in India, HTTPS, backups, monitoring, mail | A restore was tested |
| 6 | **Security gaps** listed in [security and privacy](security-and-privacy.md#5-before-going-live) | Each is closed or accepted in writing |
| 7 | **Trial with 20 to 50 people** | We know how many enter the rewards they received |

## 3. Next features

In order of expected benefit:

1. Entering rewards per statement, because many banks do not show them per purchase.
2. Standard EMI in the forms. The engine already supports it.
3. Milestone benefits, such as a voucher after a yearly spend.
4. Pasting a transaction alert to fill the purchase form.
5. Hindi.
6. Showing how far current cards are from the best verified card per category.

## 4. Only with an agreement or permission

| Idea | Condition |
|---|---|
| Live prices or offers from shops | A contract or an official interface. No scraping |
| Bank or card network data | Partnership |
| Reading email | Google's review for restricted access, and clear consent |
| Commission from banks | Legal review and disclosure. It must never influence a ranking |

## 5. Not planned

Holding money, paying bills, storing card numbers, asking for bank logins, and lending.
