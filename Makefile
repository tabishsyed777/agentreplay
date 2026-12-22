.PHONY: install-sdk install-engine install-server test test-sdk test-engine test-server \
        lint lint-py lint-ts typecheck typecheck-py build-dashboard quality coverage e2e

# Python interpreter. Defaults to `python3`; override with `make PY=...`.
# Quote the path if it contains spaces, e.g. make PY="/path with space/python".
PY ?= python3

# AgentReplay monorepo packages.
SDK_DIR := packages/python-sdk
ENGINE_DIR := packages/replay-engine

install-sdk:
	"$(PY)" -m pip install -e "$(SDK_DIR)[remote]"

install-engine:
	"$(PY)" -m pip install -e "$(ENGINE_DIR)"

install-server: install-sdk install-engine
	"$(PY)" -m pip install fastapi uvicorn

test-sdk: install-sdk
	"$(PY)" -m pytest "$(SDK_DIR)/tests" -q

test-engine: install-engine
	"$(PY)" -m pytest "$(ENGINE_DIR)/tests" -q

test-server: install-server
	"$(PY)" -m pytest server/tests -q

test: test-sdk test-engine test-server

e2e: install-server
	"$(PY)" e2e_all_workflows.py

coverage: install-sdk install-engine
	"$(PY)" -m pytest "$(SDK_DIR)/tests" "$(ENGINE_DIR)/tests" server/tests -q \
		--cov="$(SDK_DIR)/agentreplay" \
		--cov="$(ENGINE_DIR)/replay_engine" \
		--cov-report=term --cov-report=html:coverage_html

lint-py:
	"$(PY)" -m ruff check "$(SDK_DIR)" "$(ENGINE_DIR)" server

lint-ts:
	cd apps/dashboard && npx eslint . --max-warnings 0

lint: lint-py lint-ts

typecheck-py:
	"$(PY)" -m mypy --strict "$(SDK_DIR)/agentreplay" "$(ENGINE_DIR)/replay_engine" server

typecheck: typecheck-py
	cd apps/dashboard && npx tsc --noEmit

build-dashboard:
	cd apps/dashboard && npx next build

quality: lint-py lint-ts test typecheck e2e build-dashboard
