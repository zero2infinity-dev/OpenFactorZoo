.PHONY: setup dev refresh scores fmt lint test build smoke smoke-debug ac-check verify
setup:
	cd backend && uv sync --group refresh
	cd frontend && npm install

dev: ## API on :8000, UI on :5173
	cd backend && uv run uvicorn app.main:app --reload --port 8000 & \
	cd frontend && npm run dev

refresh: ## download the returns, work out every verdict and rebuild what we can (about 5 minutes, or 8 when it downloads the SEC accounts)
	cd backend && uv run --group refresh python -m app.refresh

scores: ## score every stock at the latest prices, for the compare page (about 5 minutes, or 8 when it downloads the SEC accounts)
	cd backend && uv run --group refresh python -m app.scores

fmt:
	cd backend && uv run ruff format . && uv run ruff check --fix .
	cd frontend && npm run format

lint:
	cd backend && uv run ruff format --check . && uv run ruff check .
	cd frontend && npm run typecheck && npm run format:check

test:
	cd backend && uv run pytest -q --cov=app --cov-report=term-missing:skip-covered

build:
	cd frontend && npm run build

smoke: build
	cd frontend && npx playwright test

smoke-debug: build
	cd frontend && npx playwright test --headed --trace on

ac-check: ## every AC in docs/spec.md belongs to a task, and every AC of a task marked done is named by a test
	@orphans=""; for ac in $$(grep -oE '\*\*AC-[0-9]+\*\*' docs/spec.md | tr -d '*' | sort -u); do \
	  grep -E '^\| T[0-9]+ ' docs/tasks.md | grep -qE "$$ac([^0-9]|$$)" || orphans="$$orphans $$ac"; done; \
	missing=""; for ac in $$(grep -E '^\| T[0-9]+ .*\| *done *\| *$$' docs/tasks.md | grep -oE 'AC-[0-9]+' | sort -u); do \
	  n=$${ac#AC-}; grep -rqiE "ac-?$$n([^0-9]|$$)" backend/tests frontend/e2e || missing="$$missing $$ac"; done; \
	  if [ -n "$$orphans$$missing" ]; then echo "ACs in no task:$${orphans:- none}. Finished ACs without tests:$${missing:- none}"; exit 1; \
	  else echo "ac-check: every AC in finished tasks has a test"; fi

verify: lint test smoke ac-check
