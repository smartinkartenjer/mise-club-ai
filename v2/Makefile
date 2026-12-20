# Mise Club v2. Run from this folder.
#   api/  FastAPI JSON API (Python), port 8002
#   web/  Next.js front end (React + TypeScript + Tailwind), port 3001
export UV_LINK_MODE := copy

.PHONY: install db migrate seed api web dev test evals evals-ai review build

install: ## install Python and Node dependencies
	cd api && uv sync
	cd web && npm install

db:      ## start Postgres (Docker) and make sure the test database exists
	cd .. && docker-compose up -d db-v2
	@until docker exec mise-v2-db pg_isready -U mise -d mise_v2 >/dev/null 2>&1; do sleep 1; done
	@docker exec mise-v2-db psql -U mise -d mise_v2 -tc "SELECT 1 FROM pg_database WHERE datname='mise_v2_test'" | grep -q 1 \
	  || docker exec mise-v2-db psql -U mise -d mise_v2 -c "CREATE DATABASE mise_v2_test OWNER mise;"

migrate: ## apply database migrations (Alembic) without touching the data
	cd api && uv run alembic upgrade head

seed:    ## wipe and rebuild the sample data (also resets the demo clock)
	cd api && uv run python -m mise_v2.seed

api:     ## the API on http://localhost:8002 (docs at /api/docs)
	cd api && uv run uvicorn mise_v2.api:app --reload --port 8002

web:     ## the site on http://localhost:3001 (needs the API running)
	cd web && npm run dev

dev:     ## API and site together; Ctrl+C stops both
	@trap 'kill 0' INT TERM; \
	(cd api && uv run uvicorn mise_v2.api:app --reload --port 8002) & \
	(cd web && npm run dev) & \
	wait

test:    ## API tests (against mise_v2_test, never calls Claude), then type-check and lint the site
	cd api && uv run pytest -q
	cd web && npx next typegen && npx tsc --noEmit && npx eslint src

evals:   ## the free evals (allergens, picks, kitchen sums, risk backtest); scores show on the staff Evals page
	cd api && uv run python -m mise_v2.evals

evals-ai: ## also the Claude evals (complaint tags, 22 chat scenarios); about $0.03 on Haiku
	cd api && uv run python -m mise_v2.evals --ai

review:  ## agent code review of v2 changes since the last review; adds to ops/code-review-log.md (Sonnet, about $0.10)
	cd api && uv run python ../ops/nightly_review.py

build:   ## production build of the site
	cd web && npx next build
