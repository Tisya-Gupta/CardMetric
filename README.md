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
uv run uvicorn app.main:app --reload         # http://localhost:8000/api/docs

cd ../frontend                               # in a second terminal
npm ci
npm run dev                                  # http://localhost:3000
```

No mail server is needed: outside production, confirmation links are shown on screen.

## Tests

```bash
cd backend && uv run pytest                  # needs the cardmetric_test database, see below
cd frontend && npm test
```

Create the test database once: `docker compose exec db createdb -U cardmetric cardmetric_test`

## Project layout

| Path | Contents |
|---|---|
| `backend/` | FastAPI modular monolith, calculation engines, migrations, tests |
| `frontend/` | Next.js web app and admin area |
| `docs/` | [Architecture](docs/architecture/README.md), [user flows](docs/user-flows.md), [flow diagrams](docs/user-flow-diagrams.md) |
| `scripts/` | Developer scripts |

## Status

| Phase | Scope | State |
|---|---|---|
| 1 | Foundation: accounts, sessions, database, app shell | Done |
| 2 | Card knowledge base and admin | Next |
| 3 | Purchase optimizer, valuation, explanations | Planned |
| 4 | Purchases and reward verification | Planned |
| 5 | Portfolio insights and card advisor | Planned |
| 6 | Receipts and shopping links | Planned |
