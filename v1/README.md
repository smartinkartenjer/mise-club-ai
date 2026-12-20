# Mise Club v1: before AI

The plain version of Mise Club, a made-up Sydney **dinner subscription**. Members get one dinner a night, on the nights they choose. Each dinner comes ready to heat or as a kit to cook. Members choose a dinner from that night's menu of 4, switch its format, skip or add nights, and track each delivery. There is no AI anywhere in v1. It is the "before" that v2 is measured against.

The business behind it (menu, prices, the daily cycle, team, members) is in `../docs/business.md`.

## Stack

```
Chrome ──► web/  Next.js 16 (React 19, TypeScript, Tailwind CSS 4, SWR)   :3000
              │  /api/* is forwarded to the API (same origin, session cookie)
              ▼
           api/  FastAPI (Python 3.12, SQLAlchemy 2)                        :8001
              │
              ▼
           PostgreSQL 17, plain: no pgvector in v1 (Docker, mise-v1-db)     :5440
```

- **`api/`:** a JSON API. All the business rules are in `api/mise_v1/rules.py`. Interactive API docs are at http://localhost:8001/api/docs.
- **`web/`:** the site. Each page is a client component that loads its data from the API with SWR. Pages that read the URL are wrapped in `<Suspense>`, as Next 16's Cache Components require.

## Run it

You need Docker (Colima works) with `docker-compose`, plus `uv` and Node 20 or newer.

```sh
make install   # Python and Node dependencies
make db        # start Postgres on port 5440
make seed      # build the sample data: 200 members, 26 weeks of history
make dev       # API on :8001 and site on http://localhost:3000. Ctrl+C stops both.
make test      # 43 API tests, then the site's type check and lint
make build     # production build of the site
```

**Log in:** `sam.taylor@example.com` / `mise-demo`. Every sample member uses the same password.
- **Sam's plan:** Two, ready to heat, Monday to Friday.
- **Allergy:** tree nuts, so Wednesday's butter chicken shows "Contains tree nuts".

## The demo clock

The site runs on a fixed clock, Monday 4 Jan 2027 at 10am. That is cut-off day for Wednesday 6 January's dinners: every dinner locks at 11:59pm two days before its night. The bar at the bottom of every page moves the clock forward through that one night:

| Clock | What you see |
|---|---|
| Mon 4 Jan, 10am | Choose or change Wednesday's dinner, switch its format, skip or add nights |
| Tue 5 Jan, 10am | Wednesday's dinners locked. Anyone who didn't choose gets Chef's choice. |
| Wed 6 Jan, 1:30pm | Packed |
| Wed 6 Jan, 3pm | Out for delivery |
| Wed 6 Jan, 8pm | Delivered. Next week's menus are out (they go live every Wednesday at 9am). |

The clock only moves forward. Run `make seed` to start the story again.

## What's in v1

- **Home:** the plan, the two formats, prices
- **Menu:** a strip of dates, and 4 dinners for the chosen night (meat, fish, vegetarian, family friendly).
  - Filters and an exact-word search: searching "quick vegetarian dinner" finds nothing. That's on purpose: it is one of the gaps v2 closes.
  - Dinners with your allergens can't be chosen.
- **My dinners:** your next 14 nights. For each night you can:
  - choose or change the dinner
  - switch between ready to heat and cook it yourself
  - skip or unskip (with a confirmation dialog)
  - add a night that isn't one of your regular nights
- **Orders:** each dinner becomes an order at its cut-off. The order page shows Packed, Out for delivery and Delivered.
- **Account:** plan size (Solo, Two or Family), default format, regular nights (at least 3), diet, allergies, where to leave the dinner, pause for 1–4 weeks, and a cancel request
- **Sign-up:** the same plan choices, plus address. A waitlist covers areas outside the 4 delivery zones.
- **Contact form**

## Where things are

| File | What it holds |
|---|---|
| `api/mise_v1/rules.py` | Every business rule: the daily timeline, prices, the allergen block, choosing, format, skip, add, pause, locking at the cut-off, Chef's choice |
| `api/mise_v1/api.py` | The JSON routes. They're thin: each one calls a rule. |
| `api/mise_v1/catalog.py` | The 40 recipes, allergens and delivery zones |
| `api/mise_v1/menu_planner.py` | Builds each night's 4-dinner menu |
| `api/mise_v1/seed.py` | The sample data, with a fixed random seed so every run is the same |
| `web/src/app/` | One folder per page (menu, dinners, orders, account, signup, …) |
| `web/src/lib/` | The API client (`api.ts`), Sydney-time date formatting (`format.ts`), shared button styles (`ui.ts`) |
| `web/public/img/recipes/` | The 40 meal photos |

**Behind the scenes:** logins, page views and cancel-page visits are recorded in `activity_events`. Star ratings exist in the sample data, but v1 has no screen for them. v2 reads both.

## Meal photos

The 40 photos (`recipe-01.webp` to `recipe-40.webp`) were made with Higgsfield (GPT Image 2.6, 1k) in one style: overhead, off-white ceramic, soft daylight. The footer says they are AI-generated illustrations.

## History

- **Front end:** v1 was first built with server-rendered Jinja pages, then moved to Next.js to match the industry-standard stack. The earlier version is saved at `../archive/v1-jinja-server-rendered.tar.gz`.
- **Business model:** it was first a weekly 4-meal box delivered on Thursdays, then changed to a nightly dinner subscription with a kitchen that runs every day.
- **Mockups:** the Higgsfield mockups in `../design/v1/` show the earlier weekly box. The look (colours, type, cards) still applies; the screens are now the ones in `../design/v1/built/`.
