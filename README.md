# Mise Club

A made-up Sydney dinner subscription, built twice to show what AI changes in a real product:

| | What it is | Status |
|---|---|---|
| [`v1/`](v1/) | The plain site, before AI: members choose dinners, switch format, skip or add nights, and track delivery. FastAPI + Next.js + PostgreSQL. | Frozen at tag `v1-before-ai` |
| `v2/` | The same site with AI added: chat helper, kitchen agent, cancel-risk score, CEO page, evals | Coming next |

- **Business:** [`docs/business.md`](docs/business.md) describes the business behind both versions: menu, prices, the daily cycle, team and sample members.
- **Design:** [`design/v1/`](design/v1/) holds the design and screenshots.

Everything here is fictional: the business, people, suppliers and numbers. Meal photos are AI-generated illustrations.

## Run v1

```sh
cd v1
make install && make db && make seed && make dev   # http://localhost:3000
```

Log in as `sam.taylor@example.com` / `mise-demo`. See [`v1/README.md`](v1/README.md) for details.
