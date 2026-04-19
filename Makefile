.PHONY: help install dev supabase-start supabase-stop supabase-restart migrate logs proxy

help: ## Show all available targets
	@grep -E '^[a-zA-Z_-]+:.*##' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*##"}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}' \
		| sort

install: ## Install Python dependencies
	pip install -r requirements.txt --break-system-packages

dev: ## Start the app (uvicorn with hot reload on port 8000)
	uvicorn app.main:app --reload --port 8000

proxy: ## Start the claude-cli-proxy on port 9099 (not required — app calls claude directly)
	node $(HOME)/claude-cli-proxy/dist/index.js

supabase-start: ## Start local Supabase (Docker)
	npx supabase start

supabase-stop: ## Stop local Supabase
	npx supabase stop

supabase-restart: ## Restart local Supabase (picks up config changes)
	npx supabase stop && npx supabase start

migrate: ## Apply database migrations to local Supabase
	npx supabase db push --local --include-all

logs: ## Tail the uvicorn log file
	tail -f /tmp/uvicorn.log
