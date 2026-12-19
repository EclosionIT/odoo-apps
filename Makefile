# Comandos locales del repositorio. `make help` los lista.
#
# ODOO_SERIES es la única fuente de la serie para el entorno local (docker-compose.yml y docker/Dockerfile
# la reciben de aquí). Es la serie de la rama, como en el CI y .pylintrc (ver "Ramas de serie" en AGENTS.md).

ODOO_SERIES ?= 20.0
# Puerto de `make up` en el equipo. Cámbielo si está ocupado: make up ODOO_PORT=8079
ODOO_PORT ?= 8069
POSTGRES_IMAGE ?= postgres:16
# Ruta local al checkout de Enterprise de la misma serie (opcional): make test ENTERPRISE_ADDONS=../enterprise
ENTERPRISE_ADDONS ?=
# Base de `make up` y `make shell`; `make test` usa TEST_DB y la recrea en cada corrida.
DB ?= dev
TEST_DB ?= test
# Módulos a probar, separados por comas. Por defecto, todos los de la raíz del repositorio.
MODULES ?= $(shell ls -d */__manifest__.py 2>/dev/null | cut -d/ -f1 | paste -sd, -)
# Un proyecto de Docker Compose por carpeta (cada worktree tiene sus contenedores y su base).
COMPOSE_PROJECT_NAME ?= $(shell basename "$(CURDIR)" | tr 'A-Z' 'a-z' | tr -c 'a-z0-9_\n-' '-')

comma := ,
ADDONS_PATH := $(if $(ENTERPRISE_ADDONS),/mnt/enterprise$(comma))/mnt/extra-addons

export ODOO_SERIES ODOO_PORT POSTGRES_IMAGE ENTERPRISE_ADDONS ADDONS_PATH DB COMPOSE_PROJECT_NAME

SHELL := bash
COMPOSE := docker compose
TEST_LOG := odoo-test.log

.DEFAULT_GOAL := help
.PHONY: help setup lint test up down shell logs clean

help: ## Lista los comandos
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  make %-8s %s\n", $$1, $$2}'
	@echo "  Serie $(ODOO_SERIES), módulos: $(MODULES)"

setup: ## Instala pre-commit y sus hooks (una vez por clon)
	scripts/bootstrap.sh

lint: ## pre-commit en todos los archivos (lo mismo que el job Lint del CI)
	pre-commit run --all-files

test: ## Base limpia, instala MODULES y corre sus pruebas; veredicto como el CI
	@test -n "$(MODULES)" || { echo "No hay módulos: defina MODULES=modulo1,modulo2"; exit 1; }
	@db_running=$$($(COMPOSE) ps -q --status running db); \
	$(COMPOSE) build -q odoo && $(COMPOSE) up -d --wait db \
	  && $(COMPOSE) exec -T db dropdb -U odoo --if-exists $(TEST_DB) \
	  || exit 1; \
	tags=$$(echo "$(MODULES)" | sed -E 's#([^,]+)#/\1#g'); \
	echo "Odoo $(ODOO_SERIES): -i $(MODULES) --test-tags=$$tags (log en $(TEST_LOG))"; \
	$(COMPOSE) run --rm -T --no-deps odoo odoo -d $(TEST_DB) --addons-path=$(ADDONS_PATH) \
	  --data-dir=/tmp/odoo-data -i "$(MODULES)" --test-enable --test-tags="$$tags" \
	  --stop-after-init --log-level=info 2>&1 | tee $(TEST_LOG) \
	  | grep -E --line-buffered ' (WARNING|ERROR|CRITICAL) |odoo\.tests\.(result|stats)|Ran [0-9]+ tests'; \
	status=$${PIPESTATUS[0]}; \
	[ -n "$$db_running" ] || $(COMPOSE) down --remove-orphans >/dev/null 2>&1; \
	python3 scripts/odoo_verdict.py $(TEST_LOG) "$$status" "$(MODULES)"

up: ## Odoo en localhost:ODOO_PORT (8069) con la base DB, para probar a mano
	$(COMPOSE) up -d --build --wait
	@echo "Odoo en http://localhost:$(ODOO_PORT) (base $(DB)). Pare con: make down"

logs: ## Log de Odoo de `make up`
	$(COMPOSE) logs -f odoo

shell: ## Shell de Odoo sobre la base DB
	$(COMPOSE) run --rm odoo odoo shell -d $(DB) --addons-path=$(ADDONS_PATH)

down: ## Para y borra los contenedores (conserva las bases)
	$(COMPOSE) down --remove-orphans

clean: ## Como down, y además borra las bases y el filestore locales
	$(COMPOSE) down --remove-orphans --volumes
	rm -f $(TEST_LOG)
