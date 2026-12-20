# Mise Club

A made-up Sydney dinner subscription, built twice to show what AI changes in a real product:

| | What it is | Status |
|---|---|---|
| [`v1/`](v1/) | The plain site, before AI: members choose dinners, switch format, skip or add nights, and track delivery. FastAPI + Next.js + PostgreSQL. | Frozen at tag `v1-before-ai` |
| [`v2/`](v2/) | The same site with AI added: chat helper, kitchen agent, cancel-risk score, CEO page, evals, nightly agent code review. Adds Claude (Haiku and Sonnet via LangChain) and pgvector. | Built |

- **Business:** [`docs/business.md`](docs/business.md) describes the business behind both versions: menu, prices, the daily cycle, team and sample members.
- **Design:** [`design/v1/`](design/v1/) holds the design and screenshots.

Everything here is fictional: the business, people, suppliers and numbers. Meal photos are AI-generated illustrations.

## Run v1

```sh
cd v1
make install && make db && make seed && make dev   # http://localhost:3000
```

Log in as `sam.taylor@example.com` / `mise-demo`. See [`v1/README.md`](v1/README.md) for details.

## Run v2

```sh
cd v2
make install && make db && make seed && make dev   # http://localhost:3001
```

v1 and v2 run side by side (ports 3000 and 3001); the header's Old version / New version switch jumps between them. Deployed, both live at one address, https://martinrajs.com/mise-club ([`deploy/`](deploy/)). See [`v2/README.md`](v2/README.md) for the AI design, eval scores and staff logins.

## For AI coding agents

[`AGENTS.md`](AGENTS.md) and [`docs/engineering/`](docs/engineering/) hold the project rules. CI ([`.github/workflows/`](.github/workflows/)) keeps v1 frozen and runs both versions' tests and v2's evals.
