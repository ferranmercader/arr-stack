.DEFAULT_GOAL := help
.PHONY: help deploy setup up configure verify vpn-check status logs update backup down test

help: ## Show this help
	@awk -F ':.*## ' '/^[a-z-]+:.*## / {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

deploy: setup up configure verify ## Install everything, from zero to ready

setup: ## Generate credentials, folders and seed settings
	@./scripts/setup.sh

up: ## Start the stack and wait until it is healthy
	docker compose up -d --wait

configure: ## Connect the applications to each other
	@docker compose --progress quiet run --rm stack configure

verify: ## Check every connection and the hardlink setup
	@docker compose --progress quiet run --rm stack verify

vpn-check: ## Confirm that qBittorrent uses the VPN
	@./scripts/vpn-check.sh

status: ## Show container status
	@docker compose ps

logs: ## Follow the logs
	@docker compose logs -f --tail 50

update: ## Pull the versions in compose.yaml and restart
	docker compose pull
	docker compose up -d --wait

backup: ## Save .env and all settings to backups/
	@./scripts/backup.sh

down: ## Stop the stack (settings and media are kept)
	docker compose down

test: ## Run the integration and kill switch tests
	./tests/integration.sh
	./tests/killswitch.sh
