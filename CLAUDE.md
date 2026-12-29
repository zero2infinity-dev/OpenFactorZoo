# CLAUDE.md

Web app: React (Vite, TypeScript) front end, FastAPI back end, SQLite. Built with the factory plugin.

## Commands
- `make setup` install deps · `make dev` API :8000 + UI :5173 · `make fmt` format
- `make verify` = lint + pytest (coverage floor 85%) + Playwright smoke. Must be green before every commit.

## Layout
- `backend/app/` FastAPI (`main.py` routes, `db.py` SQLite, add `routes_*.py` per feature). Tests in `backend/tests/`.
- `frontend/src/` React. Browser tests in `frontend/e2e/`.
- `docs/` brief, spec, tasks, `adr/`. `deploy/` deploy script and configs.

## Workflow
`/factory:spec` -> the owner approves -> `/factory:build-slice` per task -> `/factory:verify` -> the owner merges -> `deploy/deploy.sh <vps|cloudflare> staging` -> the owner approves production.

## Rules
- The approved `docs/spec.md` is the contract. Test names cite AC ids. Don't edit the spec or tests to fit the code.
- API routes live under `/api`. SQLite via stdlib `sqlite3` with parameterised queries only. Schema changes go in `db.SCHEMA` and must be idempotent.
- Pushing to `main` is allowed.
- Never do: merge, run `deploy.sh ... production`, touch `.env*`, `.github/`, or put secrets in the repo.
- Keep it small: no new dependency without an ADR.
