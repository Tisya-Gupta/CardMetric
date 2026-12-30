# CardMetric: User-Flow Diagrams

Companion to [user-flows.md](user-flows.md). One diagram per workflow. Rectangles are screens or actions, diamonds are decisions, rounded boxes are start or end points. Subgraphs separate what the user does, what the browser does and what the server does.

| # | Diagram | Phase |
|---|---|---|
| 1 | [Overall application journey](#1-overall-application-journey) | 1–4 |
| 2 | [First-time onboarding](#2-first-time-onboarding) | 1 |
| 3 | [Card selection](#3-card-selection) | 1 |
| 4 | [Smart Purchase Optimizer](#4-smart-purchase-optimizer) | 1 |
| 5 | [Reward point valuation](#5-reward-point-valuation) | 1 |
| 6 | [Transaction recording](#6-transaction-recording) | 2 |
| 7 | [Reward verification](#7-reward-verification) | 2 |
| 8 | [Explainable recommendations](#8-explainable-recommendations) | 1 |
| 9 | [Portfolio analysis](#9-portfolio-analysis) | 3 |
| 10 | [Card Fit Advisor](#10-card-fit-advisor) | 3 |
| 11 | [Receipt intelligence](#11-receipt-intelligence) | 4 |
| 12 | [Admin card knowledge base](#12-admin-card-knowledge-base) | 1 |
| 13 | [Navigation sitemap](#13-navigation-sitemap) | 1–4 |

---

## 1. Overall application journey

```mermaid
flowchart TD
    Start([Visitor]) --> Landing[Landing page]
    Landing --> HasAcc{Has an account?}
    HasAcc -->|No| Register[Register and verify email]
    HasAcc -->|Yes| Login[Log in]
    Register --> Login
    Login --> Dash[Dashboard]

    subgraph PREDICT [PREDICT: before payment]
        Compare[Smart Purchase form] --> Results[Three rankings]
        Results --> Why[Explanation and sources]
    end
    subgraph VERIFY [VERIFY: after rewards arrive]
        Record[Record purchase] --> Expected[Expected rewards saved]
        Expected --> Actual[Enter actual rewards]
        Actual --> Report[Reconciliation report]
    end
    subgraph OPTIMIZE [OPTIMIZE: over time]
        Insights[Portfolio insights] --> Advisor[Card Advisor inbox]
    end

    Dash --> Compare
    Why --> Buy[User pays on the merchant's own site or store]
    Buy --> Record
    Report --> Insights
    Advisor --> Better[Better card choice next time]
    Better --> Compare
```

## 2. First-time onboarding

```mermaid
flowchart TD
    A([Landing page]) --> B[Click Create account]
    B --> C[Enter name, email, password, 18+ and privacy consent]
    C --> D{Details valid?}
    D -->|No| C1[Inline field errors] --> C
    D -->|Yes| E[Server creates an unverified account]
    E --> F[Check your email screen]
    F --> G[Open verification link]
    G --> H{Link valid and not expired?}
    H -->|No| H1[Link expired: request a new one] --> F
    H -->|Yes| I[Email verified] --> J[Log in]
    J --> K{Credentials correct and verified?}
    K -->|No| K1[Generic error or resend link] --> J
    K -->|Yes| L[Welcome: which cards do you hold?]
    L --> M{Add cards now?}
    M -->|Add| N[Pick one or more cards] --> O[Dashboard]
    M -->|Skip| O
    O --> P[First purchase comparison]
```

## 3. Card selection

```mermaid
flowchart TD
    A([My Cards]) --> B{Any cards added?}
    B -->|No| B1[Empty state with search] --> C
    B -->|Yes| B2[List of selected cards] --> C[Search by bank or card name]
    C --> D{Results found?}
    D -->|No| D1[No results: check spelling or clear the filter] --> C
    D -->|Yes| E[Open card details]
    E --> F{Published verified rules?}
    F -->|No| F1[Marked Not verified yet: can be added but cannot be compared]
    F -->|Yes| G[Benefits, caps, exclusions, redemption values, sources]
    F1 --> H[Click Add card]
    G --> H
    H --> I{Already in the profile?}
    I -->|Yes| I1[Card already added]
    I -->|No| J[Confirm nickname and statement day]
    J --> K[Server stores the card variant only, never a card number]
    K --> L[Card is available in Smart Purchase]
    B2 --> R[Remove card] --> R1{Confirm removal?}
    R1 -->|No| B2
    R1 -->|Yes| R2[Card removed, past purchases kept] --> A
```

## 4. Smart Purchase Optimizer

```mermaid
flowchart TD
    subgraph U [User]
        A([Compare a purchase]) --> B[Enter product, merchant, amount, date, payment mode]
        B --> B0[Optional: paste a shopping link]
        B --> C[Choose cards to compare]
        C --> D[Click Compare cards]
    end
    subgraph F [Browser]
        D --> E{Form valid?}
        E -->|No| E1[Inline errors] --> B
        B0 --> U1{Link recognised?}
        U1 -->|Yes| U2[Fill merchant and suggested product name] --> B
        U1 -->|No| U3[Ask for manual entry, comparison still works] --> B
        E -->|Yes| G[Analysis screen]
    end
    subgraph S [Server]
        G --> H[Load rule version valid on the purchase date]
        H --> I{Published rules for this card?}
        I -->|No| I1[Mark card UNSUPPORTED with the reason]
        I -->|Yes| J[Find offers valid on the date]
        J --> K[Build card x payment mode x compatible offer set]
        K --> L[Check conditions: true, false or unknown]
        L --> M[Apply exclusions, earn rates and caps]
        M --> N[Value the points, add the fees]
        N --> O[Expected, worst and best result]
        O --> P[Three rankings and the questions that change the winner]
    end
    I1 --> P
    P --> Q[Comparison results]
    Q --> R{Any question that changes the winner?}
    R -->|Yes| R1[Answer yes or no] --> H
    R -->|No| T[Open the recommended card]
    T --> V[Read the explanation]
    V --> W[Pay independently at the merchant]
    W --> X[Click I bought this]
```

## 5. Reward point valuation

```mermaid
flowchart TD
    A([Comparison result, card page or main menu]) --> B[Reward valuation]
    B --> C[Choose card and enter points]
    C --> D{Card has verified redemption options?}
    D -->|No| D1[No verified redemption values: nothing is estimated]
    D -->|Yes| E[Server loads redemption options]
    E --> F[Per option: rate, fee, GST, minimum points, monthly limit]
    F --> G{Points above the minimum?}
    G -->|No| G1[Show value with Below minimum warning]
    G -->|Yes| H[Net rupee value]
    G1 --> I[Compare all options]
    H --> I
    I --> J{Option suspended or limited?}
    J -->|Yes| J1[Listed separately, never the default]
    J -->|No| K[Highlight the best realistic option]
    K --> L[Show how it was calculated]
```

## 6. Transaction recording

```mermaid
flowchart TD
    A([I bought this]) --> C[Form pre-filled from the comparison]
    B([Record purchase]) --> C2[Empty form]
    C --> D[Confirm merchant, amount, date and card actually used]
    C2 --> D
    D --> E{Valid?}
    E -->|No| E1[Inline errors] --> D
    E -->|Yes| F{Same submission already saved?}
    F -->|Yes| F1[Open the existing purchase]
    F -->|No| G[Save transaction]
    G --> H{Linked to a comparison?}
    H -->|Yes| I[Store the original recommendation as AT_RECOMMENDATION]
    H -->|No| J
    I --> J[Recalculate with rules valid on the transaction date]
    J --> K[Store AT_TRANSACTION prediction, immutable]
    K --> L{Different card, amount or rule version?}
    L -->|Yes| L1[Explain why the expectation changed]
    L -->|No| M
    L1 --> M[Status: Awaiting rewards]
```

## 7. Reward verification

```mermaid
flowchart TD
    A([Purchase history]) --> B[Open a purchase]
    B --> C[See the expected rewards]
    C --> D{Rewards posted yet?}
    D -->|No| D1[Awaiting rewards, with the expected date]
    D -->|Yes| E[Enter actual rewards and credit date]
    E --> F[Server reconciles]
    F --> G{Refunded in full?}
    G -->|Yes| G1[INVALIDATED BY REFUND]
    G -->|No| H{Within tolerance?}
    H -->|Yes| H1[MATCHED]
    H -->|No| I{Is a bonus still pending?}
    I -->|Yes| D1
    I -->|No| J[Test each hypothesis with the rules engine]
    J --> K{How many explain the number?}
    K -->|One, premise known| K1[EXPLAINED DIFFERENCE]
    K -->|One or more, needs a fact| K2[INSUFFICIENT INFORMATION with a question]
    K -->|None, facts complete| K3[NEEDS INVESTIGATION with a message for the bank]
    K2 --> L{User answers}
    L -->|Yes| K1
    L -->|No| K3
    L -->|Not sure| K2
```

## 8. Explainable recommendations

```mermaid
flowchart TD
    A([Comparison results]) --> B[Open a card result]
    B --> C[Plain-language summary]
    C --> D[Expand How we calculated this]
    D --> E[Receipt: discount, fees, rewards, caps, valuation, total]
    E --> F[Conditions checked: met, not met, unknown]
    F --> G[Assumptions and exclusions]
    G --> H[Rule version, last verified date, official source]
    H --> I{Is any assumption wrong?}
    I -->|Yes| J[Correct the fact] --> K[Server recalculates as a new comparison] --> A
    I -->|No| L[Decide and buy]
    subgraph S [Server]
        T[Stored calculation trace] --> C
        T --> E
        T --> F
    end
```

## 9. Portfolio analysis

```mermaid
flowchart TD
    A([Portfolio insights]) --> B[Choose 3, 6 or 12 months]
    B --> C[Load recorded purchases and declared spending]
    C --> D{Enough data?}
    D -->|No| D1[Insufficient data: record purchases or declare monthly spend]
    D1 --> D2[Edit spending profile] --> C
    D -->|Yes| E[Group by category]
    E --> F[Simulate every held card per category]
    F --> G[Reward coverage and best card held]
    G --> H[Overlapping benefits]
    G --> I[Purchases where another held card would have earned more]
    H --> J[Insight list with a data-basis notice]
    I --> J
    J --> K[Open a category to compare a purchase]
```

## 10. Card Fit Advisor

```mermaid
flowchart TD
    A([Card Advisor inbox]) --> B[Click Refresh analysis]
    B --> C{Enough spending data?}
    C -->|No| C1[Not enough data yet]
    C -->|Yes| D[Yearly rewards with the current cards]
    D --> E[Simulate each supported card added to the portfolio]
    E --> F[Extra rewards minus annual fee and GST]
    F --> G{Best net gain above the threshold?}
    G -->|No| H[You already have sufficient cards]
    G -->|Yes| I[One suggestion with full breakdown]
    I --> J[Compare existing and suggested card]
    J --> K{Decision}
    K -->|Save| K1[Saved]
    K -->|Dismiss| K2[Hidden for 90 days]
    K -->|Visit bank| K3[Official bank page in a new tab]
```

## 11. Receipt intelligence

```mermaid
flowchart TD
    A([Upload receipt]) --> B{Type and size allowed?}
    B -->|No| B1[Unsupported file or too large] --> A
    B -->|Yes| C[Processing]
    C --> D{Text readable?}
    D -->|No| D1[Could not read it: enter details manually]
    D -->|Yes| E[Suggested merchant, amount, date, description]
    E --> F{Looks like a receipt?}
    F -->|No amount found| F1[Warning, empty fields to fill]
    F -->|Yes| G[Review and edit]
    F1 --> G
    D1 --> G
    G --> H[User chooses the card actually used]
    H --> I{Confirm?}
    I -->|Discard| I1[File and extracted text deleted]
    I -->|Confirm| J[Purchase created with expected rewards]
    J --> K[Uploaded file deleted]
```

## 12. Admin card knowledge base

```mermaid
flowchart TD
    subgraph E [Editor]
        A([Admin login]) --> B[Card catalogue]
        B --> C[Create or open a card product]
        C --> D[Upload official document or add its URL and text]
        D --> F[Run extraction]
        G[Correct, accept or reject each candidate] --> H[Rule draft with citations]
        H --> I[Submit for review]
    end
    subgraph S [Server]
        F --> F1[Extract text and propose candidate rules]
        F1 --> F2[Check that each quote exists in the source]
        F2 --> G
        P1[Close the previous version, freeze the new one, write the audit log]
    end
    subgraph R [Reviewer, a different person]
        I --> J[Compare with the official source and previous version]
        J --> K{Correct?}
        K -->|No| K1[Reject with a reason] --> H
        K -->|Yes| L[Approve]
        L --> M{Citations and test calculations pass?}
        M -->|No| M1[Publishing blocked with the list of problems] --> H
        M -->|Yes| N[Publish with an effective date]
    end
    N --> P1 --> Q([Available to the optimizer])
```

## 13. Navigation sitemap

```mermaid
flowchart LR
    Root([CardMetric]) --> Public
    Root --> App
    Root --> Admin
    subgraph Public [Public]
        P1[Landing] --- P2[How it works] --- P3[Register] --- P4[Log in] --- P5[Privacy] --- P6[Terms]
    end
    subgraph App [Signed-in app]
        D[Dashboard]
        SP[Smart Purchase] --> SPR[Results] --> SPE[Explanation]
        SP --> SPH[Past comparisons]
        PH[Purchases] --> PHN[Record purchase]
        PH --> PHD[Purchase detail and report]
        PH --> RC[Receipts]
        RI[Rewards] --> RV[Verification]
        RI --> RP[Point valuation]
        PI[Insights]
        CA[Advisor] --> CAD[Recommendation detail]
        MC[My Cards] --> MCD[Card details]
        ST[Settings and privacy]
    end
    subgraph Admin [Separate admin app]
        AL[Admin login] --> AD[Overview]
        AD --> AI[Issuers]
        AD --> AC[Card catalogue] --> AV[Rule version]
        AD --> AS[Source documents] --> AX[Extraction review]
        AD --> AQ[Review queue]
        AD --> AO[Merchant offers]
        AD --> AA[Audit log]
    end
```
