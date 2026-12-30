# CardMetric

**Make every credit-card purchase count.**

CardMetric is a credit-card intelligence engine for India. It compares the cards you already hold for one purchase, explains the recommendation line by line, and later checks that the rewards you were promised actually arrive.

- **Predict**, before payment: which card costs least, earns most, and is cheapest after rewards?
- **Verify**, after rewards arrive: do they match the card's terms, and if not, why?
- **Optimize**, over time: which card fits which spending, and is another card worth its fee?

It is not a wallet. It never asks for card numbers, CVV, OTP, bank logins or email access.

## Run it locally

You need Docker, [uv](https://docs.astral.sh/uv/) and Node.js 24.

```bash
docker compose up -d db                      # PostgreSQL on port 5433

cd backend
cp .env.example .env
uv sync --all-extras
uv run alembic upgrade head
uv run python -m app.cli.seed --demo         # categories, shops, fictional cards, demo accounts
uv run uvicorn app.main:app --reload         # http://localhost:8000/api/docs

cd ../frontend                               # in a second terminal
npm ci
npm run dev                                  # http://localhost:3000
```

No mail server is needed: outside production, confirmation links are shown on screen.

Or run everything in Docker and open http://localhost:3000:

```bash
docker compose --profile full up --build
```

### Demo accounts (local only)

| Account | Where | Email | Password |
|---|---|---|---|
| User | `/login` | `demo@example.com` | `cardmetric-demo` |
| Editor | `/admin/login` | `editor@example.com` | `cardmetric-demo` |
| Reviewer | `/admin/login` | `reviewer@example.com` | `cardmetric-demo` |

The demo seed refuses to run when `APP_ENV=production`. Real administrators are created with
`uv run python -m app.cli.create_admin EMAIL NAME EDITOR`.

Run `uv run python -m app.cli.daily` once a day (for example with cron). It checks purchases whose waiting time
ended, emails reminders to people who switched them on, and deletes receipts nobody confirmed for 7 days.

Demo banks, cards and shops are fictional and marked **Demo**. A few real cards are listed without any reward rates, because rates appear only after an editor and a reviewer have checked them against the bank's own document.

## Tests

```bash
cd backend && uv run pytest                  # needs the cardmetric_test database, see below
cd frontend && npm test
scripts/e2e.sh                               # browser tests, on their own ports and database
```

Create the test database once: `docker compose exec db createdb -U cardmetric cardmetric_test`

## Project layout

| Path | Contents |
|---|---|
| `backend/` | FastAPI modular monolith, calculation engines, migrations, tests |
| `frontend/` | Next.js web app and admin area |
| `docs/` | See below |
| `scripts/` | Developer scripts |

## Documentation

| Document | Contents |
|---|---|
| [User flows](docs/user-flows.md) and [diagrams](docs/user-flow-diagrams.md) | Every page, action and state |
| [Calculation engine](docs/calculation-engine.md) | How each number is worked out, with an example |
| [Database schema](docs/database-schema.md) | Tables, ER diagrams, guards |
| [API specification](docs/api-specification.md) | Routes, errors, limits |
| [Security and privacy](docs/security-and-privacy.md) | What is stored, how it is protected, what is missing before launch |
| [Development roadmap](docs/development-roadmap.md) | Finished phases and next steps |
| [Architecture](docs/architecture/README.md) | The complete design and the reasons behind it |

## Status

| Phase | Scope | State |
|---|---|---|
| 1 | Foundation: accounts, sessions, database, app shell | Done |
| 2 | Card knowledge base and admin | Done |
| 3 | Purchase optimizer, offers, valuation, explanations | Done |
| 4 | Purchases and reward verification | Done |
| 5 | Portfolio insights and card advisor | Done |
| 6 | Receipts, shopping links, data download | Done |
