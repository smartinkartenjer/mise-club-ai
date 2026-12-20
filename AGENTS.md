# Mise Club

A made-up Sydney dinner subscription, built twice: `v1/` is the plain site (the "before"), `v2/` is the same site with AI added. The business facts (menu, prices, cut-offs, team, sample members) live in `docs/business.md`; read it before changing anything members or staff see.

## Ground rules

- **v1 is frozen** at tag `v1-before-ai`. Make every change in `v2/`; CI fails if `v1/` differs from the tag.
- **Every dinner change goes through `rules.py`** (cut-off, allergens, diet, menu). The chat, the kitchen and the API call into it; none of them write `Dinner` rows themselves.
- **The member confirms every change the AI suggests.** The chat proposes (a `PendingAction` card); only the Confirm endpoint applies it.
- **The demo clock is fixed** at Mon 4 Jan 2027 10am Sydney (`config.DEFAULT_DEMO_NOW`). Dates in code, seed and tests follow it; the real clock is used only for the AI spending cap.
- Fictional data only. Placeholder emails end in `example.com`; the password for every sample login is `mise-demo`.

## Working in this repo

- Run everything through each version's `Makefile`; each target has a one-line comment. Docker is Colima with `docker-compose` (hyphenated); Postgres is on 5440 (v1) and 5441 (v2, with pgvector).
- The repo sits on an external disk: keep `UV_LINK_MODE=copy` (the Makefiles set it).
- After changing `v2/api/mise_v2/models.py`, add a migration: `cd v2/api && uv run alembic revision --autogenerate -m "..."`. A test fails while models and migrations differ.
- Done means `make test` passes in `v2/` (API tests, type check, lint), and `make evals` still passes when AI or picking code changed.
- Before changing v2's AI code (`v2/api/mise_v2/`, `v2/api/evals/`, `v2/ops/`), read `docs/engineering/ai.md`.
- Before changing the v2 site (`v2/web/`), read `docs/engineering/web.md`.
- Secrets live in `v2/api/.env` (git-ignored). Read keys from the environment; never print, log or commit them.
