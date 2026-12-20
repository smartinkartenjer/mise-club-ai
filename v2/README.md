# Mise Club v2: with AI

The same dinner subscription as [`../v1`](../v1), with AI added where it saves people time: a chat helper for members, a kitchen agent, cancel-risk scores, a CEO page, and evals that measure each feature. What each feature does for the business is in [`../docs/business.md`](../docs/business.md) (section 12); this file covers how it's built and run.

## Stack

```
Chrome ──► web/  Next.js 16 (React 19, TypeScript, Tailwind CSS 4, SWR)          :3001
              │  /api/* is forwarded to the API (same origin, session cookie)
              ▼
           api/  FastAPI (Python 3.12, SQLAlchemy 2, Alembic)                     :8002
              │   LangChain agents on Claude: Haiku 5.5 (chat), Sonnet 5.5 (kitchen)
              │   fastembed bge-small-en-v1.5 for chat search (runs locally, free)
              ▼
           PostgreSQL 17 with pgvector (Docker, mise-v2-db)                      :5441
```

pgvector arrives only in v2, for one job: searching a member's past chats by meaning. Everything else (taste profile, ratings, dinners, risk scores) sits in ordinary tables.

## Run it

You need Docker (Colima works) with `docker-compose`, plus `uv` and Node 20 or newer. For the AI features, put a Claude API key in `api/.env` (git-ignored):

```sh
echo 'ANTHROPIC_API_KEY=sk-ant-...' > api/.env && chmod 600 api/.env
```

Without a key everything still works: the chat offers a person instead, the kitchen shows numbers without a brief, and win-back emails use a template.

```sh
make install   # Python and Node dependencies
make db        # start Postgres + pgvector on port 5441
make seed      # sample data: 200 members, 26 weeks of history, 9 weeks of chats
make dev       # API on :8002 and site on http://localhost:3001. Ctrl+C stops both.
make test      # 61 API tests (no Claude calls), then the site's type check and lint
make evals     # free evals; make evals-ai adds the Claude ones (about $0.03)
make review    # agent code review of new commits (about $0.10)
```

**Logins** (password `mise-demo` for all):
- **Member:** `sam.taylor@example.com`. Sam is on the Two plan, ready to heat, Monday to Friday, allergic to tree nuts, and hasn't done the taste quiz yet, so the chat starts with it.
- **Staff:** `/staff/login` with `tom` (head chef), `ben` (kitchen), `priya` or `jordan` (care), `ana` (marketing), `nadia` (CEO), each `@staff.example.com`.

The demo clock is the same as v1's: Monday 4 January 2027, 10am, cut-off day for Wednesday's dinners.

## Old version / New version

The header has a switch between v1 and v2. Locally it jumps between :3000 and :3001 (run v1 and v2 side by side); on the server both live at one address, martinrajs.com/mise-club, and the switch sets a cookie the proxy routes on. The sites are built with that base path (`MISE_BASE_PATH`); locally it's empty. A visitor logged in as Sam stays logged in. See `../deploy/README.md`.

## How the AI is put together

**Chat helper** (`api/mise_v2/chat.py`): a LangChain agent on Haiku with ten tools.
- **Context:** each turn it gets the member's plan, allergies, taste profile and the summary of their last chat. Anything live (nights, menus, picks) it fetches through tools, so it never works from stale data.
- **Tools:** `get_my_nights`, `get_menu`, `find_dinners`, `suggest_dinners`, `propose_changes`, `update_taste_profile`, `search_past_chats` (pgvector), `rate_dinner`, `hand_off`, `request_cancel`.
- **Changes:** `propose_changes` dry-runs each change through `rules.py` inside a savepoint, then rolls back and shows a card. Only the member's Confirm applies it, so the allergen block and cut-offs hold whatever the model says.
- **Cancelling:** `request_cancel` does two things in code: it hands off to a person and offers a 2-week pause. It's one tool rather than two steps because Haiku sometimes forgot one of the two.
- **Picks:** `picks.py` scores each night's dinners from the member's ratings and profile. That's plain code; the model only turns the facts it returns into a one-line reason.
- **When a chat ends:** Haiku writes a summary and complaint tags (these feed the risk score), and the chat is embedded for search.

**Kitchen agent** (`kitchen.py`): the numbers (prep, allergy orders, supplier orders rounded to whole packs, stock flags) are computed in code and tested to the cent. Sonnet reads them and writes a short brief with anything else worth flagging. The head chef approves before orders count as sent.

**Cancel risk** (`risk.py`): fixed, explainable rules, not a model. They're listed in `docs/business.md`. Haiku drafts the win-back emails.

**Cost and safety:** every call goes through `ai.model()`.
- Each call is logged in `ai_calls` with tokens and dollars; the CEO page reads this table.
- A daily cap ($5) stops further calls. The cap is checked before each turn, so one turn can overshoot it by a cent or so.
- Tracing to LangSmith is forced off, so member chats stay in the app.

## Evals

`python -m mise_v2.evals` scores each feature on known answers and stores the result in `eval_runs` (shown on the staff Evals page). CI runs the free suites and fails if a v2 score drops below its bar.

| Suite | What it checks | v1 | v2 |
|---|---|---|---|
| allergen_safety | No pick or delivery ever contains the member's allergen (20,500 checked) | 100% | 100% |
| pick_quality | The top pick matches a dinner the member later rated 4★+ (held-out ratings) | 43% | 54% |
| kitchen_totals | Supplier order lines match a hand calculation | n/a | 86/86 |
| risk_backtest | Cancellers flagged 2+ weeks before they cancelled (3% false alarms) | 0% | 60% |
| complaint_tags | Haiku tags complaints in chat summaries | n/a | 24/24 |
| chat_scenarios | 22 scripted chats: right tools, right proposal, no allergens, hand-offs, wrapping up | n/a | 98% over 5 runs of the first 21; 22 of 22 on the latest run; about $0.03 a run |

On the chat scenarios Sonnet scored 19 of 20 in one run at about $0.45 a run, which is why the chat runs on Haiku.

## Engineering

- **Migrations:** Alembic, in `api/migrations/`. The seed builds the schema with them too, and a test fails if `models.py` and the migrations disagree.
- **Tests:** a scripted stand-in model (`tests/fakes.py`) drives the real agent and tools with no API calls. API tests roll back after each test instead of reseeding.
- **CI** (`../.github/workflows/ci.yml`): checks that v1 is unchanged since tag `v1-before-ai`, then runs v1's tests, and v2's tests, evals and build.
- **Nightly review** (`ops/nightly_review.py`, `../.github/workflows/nightly-review.yml`): a Sonnet agent reads the day's diff, can open files and search the code, and adds its findings to `ops/code-review-log.md`. It never edits code. The first entry is a baseline review of the AI code; six of its seven findings were fixed the same day.
- **Rules for AI coding agents:** `../AGENTS.md`, plus `../docs/engineering/` for the AI code and the site.

## Where things are

| File | What it holds |
|---|---|
| `api/mise_v2/rules.py` | v1's business rules, used by everything that changes a dinner |
| `api/mise_v2/ai.py` | The one door to Claude: model choice, cost log, spending cap, test stand-in, embeddings |
| `api/mise_v2/chat.py` | The chat agent: prompt, context, tools, summaries, search |
| `api/mise_v2/picks.py` | Dinner scoring from ratings and the taste profile |
| `api/mise_v2/kitchen.py`, `kitchen_data.py` | Kitchen numbers and brief; suppliers, ingredients, recipes' quantities |
| `api/mise_v2/risk.py` | Cancel-risk rules and win-back drafts |
| `api/mise_v2/api_v2.py` | Routes for chat, taste profile and staff pages |
| `api/mise_v2/evals.py`, `api/evals/` | The eval suites and their test cases |
| `api/mise_v2/seed_v2.py` | v2's sample data on top of v1's: staff, profiles, chats, hand-offs, risk history, kitchen runs |
| `web/src/components/chat-panel.tsx` | The chat window and its cards |
| `web/src/app/profile/`, `web/src/app/staff/` | My tastes page; staff pages |
