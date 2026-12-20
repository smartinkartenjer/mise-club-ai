# Mise Club v1. Run from this folder.
#   api/  FastAPI JSON API (Python), port 8001
#   web/  Next.js front end (React + TypeScript + Tailwind), port 3000
export UV_LINK_MODE := copy

.PHONY: install db seed api web dev test build

install: ## install Python and Node dependencies
	cd api && uv sync
	cd web && npm install

db:      ## start Postgres (Docker) and make sure the test database exists
	cd .. && docker-compose up -d db-v1
	@until docker exec mise-v1-db pg_isready -U mise -d mise_v1 >/dev/null 2>&1; do sleep 1; done
	@docker exec mise-v1-db psql -U mise -d mise_v1 -tc "SELECT 1 FROM pg_database WHERE datname='mise_v1_test'" | grep -q 1 \
	  || docker exec mise-v1-db psql -U mise -d mise_v1 -c "CREATE DATABASE mise_v1_test OWNER mise;"

seed:    ## wipe and rebuild the sample data (also resets the demo clock)
	cd api && uv run python -m mise_v1.seed

api:     ## the API on http://localhost:8001 (docs at /api/docs)
	cd api && uv run uvicorn mise_v1.api:app --reload --port 8001

web:     ## the site on http://localhost:3000 (needs the API running)
	cd web && npm run dev

dev:     ## API and site together; Ctrl+C stops both
	@trap 'kill 0' INT TERM; \
	(cd api && uv run uvicorn mise_v1.api:app --reload --port 8001) & \
	(cd web && npm run dev) & \
	wait

test:    ## API tests (against mise_v1_test), then type-check and lint the site
	cd api && uv run pytest -q
	cd web && npx tsc --noEmit && npx eslint src

build:   ## production build of the site
	cd web && npx next build
