# Every step of the pipeline. Run `make` or `make help` to list commands.
.PHONY: help \
	list-containers start-dependencies _start-dev stop-dependencies rebuild-dev enter-container show-container-logs \
	all offline pipeline fetch catalog normalize import references lean check lean-diff analyze report export crosscheck reviews fixtures site readme portal \
	full full-pipeline full-export full-offline test clean

PY            ?= python3
AS_OF         ?= 2026-12-10
PORTAL_OUT    ?= build/site/lei
FULL          ?= build/full
FULL_SNAPSHOT ?= data/snapshots/$(AS_OF)-all
SNAPSHOT_URL  ?=

# Execution mode for pipeline and test targets:
#   auto (default outside CI)  run inside the dev container when it is running, else on the host
#   1                          require the dev container (fail if it is not running)
#   0 (default in CI)          always run on the host (also set inside the container image)
USE_CONTAINER ?= $(if $(CI),0,auto)

ifeq ($(filter $(USE_CONTAINER),auto 1 0),)
$(error Unsupported USE_CONTAINER=$(USE_CONTAINER). Use auto, 1, or 0)
endif

ifdef CONTAINER_ENGINE
ifeq ($(filter $(CONTAINER_ENGINE),docker apple),)
$(error Unsupported CONTAINER_ENGINE=$(CONTAINER_ENGINE). Use docker or apple)
endif
endif

# Reads a key from an optional .env file, stripping CRLF, inline comments, and surrounding quotes.
ifneq ($(wildcard .env),)
READ_ENV = $(shell sed -n 's/^$(1)=//p' .env 2>/dev/null | head -1 | tr -d '\r' | sed 's/[[:space:]]*\#.*//; s/^[[:space:]]*//; s/[[:space:]]*$$//; s/^"\(.*\)"$$/\1/; s/^'\''\(.*\)'\''$$/\1/')
else
READ_ENV =
endif

# Optional container development settings. Values may also come from .env (see .env.example).
ifndef PROJECT_NAME
PROJECT_NAME := $(or $(call READ_ENV,PROJECT_NAME),portugalean)
endif
ifndef PORT
PORT := $(or $(call READ_ENV,PORT),8000)
endif
ifndef PYTHON_VERSION
PYTHON_VERSION := $(or $(call READ_ENV,PYTHON_VERSION),3.12)
endif
ifndef CONTAINER_USER
CONTAINER_USER := $(call READ_ENV,CONTAINER_USER)
endif

# Container engine: docker or apple (Apple's `container` CLI on macOS).
# Probe runtimes at most once, and skip probing for bare `make`, `make help`, and USE_CONTAINER=0
# (unless a container lifecycle target is explicitly requested).
_CONTAINER_GOALS := list-containers start-dependencies _start-dev stop-dependencies rebuild-dev enter-container show-container-logs
_NEEDS_PROBE := $(or \
	$(filter $(_CONTAINER_GOALS),$(MAKECMDGOALS)), \
	$(and $(filter-out 0,$(USE_CONTAINER)),$(filter-out help,$(MAKECMDGOALS))))

ifneq ($(strip $(_NEEDS_PROBE)),)
_PROBE := $(shell \
	if [ "$(CONTAINER_ENGINE)" = "apple" ]; then \
		container ls -q 2>/dev/null | grep -Fqx '$(PROJECT_NAME)' && echo "apple:1" || echo "apple:0"; \
	elif [ "$(CONTAINER_ENGINE)" = "docker" ]; then \
		docker ps --format '{{.Names}}' 2>/dev/null | grep -Fqx '$(PROJECT_NAME)' && echo "docker:1" || echo "docker:0"; \
	elif out=$$(docker ps --format '{{.Names}}' 2>/dev/null); then \
		printf '%s\n' "$$out" | grep -Fqx '$(PROJECT_NAME)' && echo "docker:1" || echo "docker:0"; \
	elif command -v container >/dev/null 2>&1; then \
		container ls -q 2>/dev/null | grep -Fqx '$(PROJECT_NAME)' && echo "apple:1" || echo "apple:0"; \
	else \
		echo "docker:0"; \
	fi)
ifndef CONTAINER_ENGINE
CONTAINER_ENGINE := $(firstword $(subst :, ,$(_PROBE)))
endif
_CONTAINER_IS_UP := $(lastword $(subst :, ,$(_PROBE)))
else
ifndef CONTAINER_ENGINE
CONTAINER_ENGINE := docker
endif
_CONTAINER_IS_UP := 0
endif

ifeq ($(CONTAINER_ENGINE),apple)
CONTAINER_CLI := container
# With --name, the container ID is the name.
LIST_RUNNING := container ls -q
# Lean 4 compilation needs more than Apple container CLI's 1 GiB default.
CONTAINER_MEMORY ?= 4G
else
CONTAINER_CLI := docker
LIST_RUNNING := docker ps --format '{{.Names}}'
endif

# Run inside the container as the invoking host user (override with CONTAINER_USER=0:0 on rootless Podman).
_EXEC_USER = $(if $(CONTAINER_USER),$(CONTAINER_USER),$$(id -u):$$(id -g))

# Development image and port, as docker/docker-compose.yml names them.
DEV_IMAGE := $(PROJECT_NAME)-dev:latest
APP_PORT  := 8000
COMPOSE   := CONTAINER_USER="$(_EXEC_USER)" PROJECT_NAME="$(PROJECT_NAME)" PORT="$(PORT)" PYTHON_VERSION="$(PYTHON_VERSION)" docker compose -p "$(PROJECT_NAME)" -f docker/docker-compose.yml

define ANNOUNCEMENT
	@printf '\n \033[92m*** %s ***\033[0m\n\n' '$1'
endef

ifeq ($(CONTAINER_ENGINE),apple)

define VALIDATE_CONTAINER_ENGINE
	@command -v container >/dev/null 2>&1 || { \
		echo "Apple container CLI not found. Install Apple container or use CONTAINER_ENGINE=docker."; \
		exit 1; \
	}
	@[ "$$(uname -s)" = "Darwin" ] || { \
		echo "Apple container runtime is only supported on macOS."; \
		exit 1; \
	}
	@container system status >/dev/null 2>&1 || container system start
endef

else

define VALIDATE_CONTAINER_ENGINE
	@command -v docker >/dev/null 2>&1 || { \
		echo "Docker CLI not found. Install Docker or use CONTAINER_ENGINE=apple."; \
		exit 1; \
	}
	@docker info >/dev/null 2>&1 || { \
		echo "The Docker daemon does not answer. Start Docker or use CONTAINER_ENGINE=apple."; \
		exit 1; \
	}
endef

endif

# Builds the development image (docker/Dev.Dockerfile). Pass --no-cache as $1 for a clean rebuild.
define BUILD_DEV_IMAGE
	@$(CONTAINER_CLI) build $1 \
		-f docker/Dev.Dockerfile \
		--build-arg PYTHON_VERSION=$(PYTHON_VERSION) \
		-t $(DEV_IMAGE) \
		.
endef

# Exact container name match: a prefix match would also catch other projects' containers.
define CONTAINER_RUNNING
$(LIST_RUNNING) 2>/dev/null | grep -Fqx '$(PROJECT_NAME)'
endef

# Fails with a clear message when the development container is not running.
define REQUIRE_UP
	$(VALIDATE_CONTAINER_ENGINE)
	@$(CONTAINER_RUNNING) || { \
		echo "$(PROJECT_NAME) is not running. Run: make start-dependencies"; exit 1; }
endef

# Allocates a TTY only when both stdin and stdout are terminals, runs as the invoking user,
# and forwards all non-empty PTLAW_* and PORTAL_SITE_URL environment variables.
define _EXEC_CMD
set --; \
[ -t 0 ] && [ -t 1 ] && set -- "$$@" -it || set -- "$$@" -i; \
set -- "$$@" --user "$(_EXEC_USER)"; \
for _v in $$(env | awk -F= '/^(PTLAW_[A-Za-z0-9_]*|PORTAL_SITE_URL)=/ {print $$1}'); do \
	eval "_val=\$$$$_v"; \
	[ -n "$$_val" ] && set -- "$$@" -e "$$_v=$$_val"; \
done; \
$(CONTAINER_CLI) exec "$$@" $1 $2
endef

define CONTAINER_EXEC
	@printf '%s\n' '$(subst ','\'',$2)'
	@$(call _EXEC_CMD,$1,bash -c '$(subst ','\'',$2)')
endef

# Runs a command inside the development container when opted in, else directly on the host
# (preserving Make's normal command echoing when running on the host).
_LIFECYCLE_IN_GOALS := $(filter start-dependencies _start-dev stop-dependencies,$(MAKECMDGOALS))
ifeq ($(USE_CONTAINER),0)
define RUN
	$1
endef
else ifeq ($(USE_CONTAINER),1)
ifeq ($(and $(filter 1,$(_CONTAINER_IS_UP)),$(if $(_LIFECYCLE_IN_GOALS),,1)),1)
define RUN
	$(call CONTAINER_EXEC,$(PROJECT_NAME),$1)
endef
else
define RUN
	$(REQUIRE_UP)
	$(call CONTAINER_EXEC,$(PROJECT_NAME),$1)
endef
endif
else ifneq ($(_LIFECYCLE_IN_GOALS),)
define RUN
	@if $(CONTAINER_RUNNING); then \
		printf '%s\n' '$(subst ','\'',$1)'; \
		$(call _EXEC_CMD,$(PROJECT_NAME),bash -c '$(subst ','\'',$1)'); \
	else \
		printf '%s\n' '$(subst ','\'',$1)'; \
		$1; \
	fi
endef
else ifeq ($(_CONTAINER_IS_UP),1)
define RUN
	$(call CONTAINER_EXEC,$(PROJECT_NAME),$1)
endef
else
define RUN
	$1
endef
endif

help: ### Prints the available commands. A command needs a comment with three cardinals after its name.
	@awk -F ':.*###' '$$0 ~ FS {printf "%22s%s\n", $$1 ":", $$2;}' \
		$(MAKEFILE_LIST) | grep -v '@awk' | sort -b
	@echo ""
	@echo "AS_OF=YYYY-MM-DD selects the snapshot date (default $(AS_OF))."

list-containers: ### Lists the project containers that are running
	$(call VALIDATE_CONTAINER_ENGINE)
	$(call ANNOUNCEMENT,Running containers of $(PROJECT_NAME) ($(CONTAINER_ENGINE)))
	@$(LIST_RUNNING) | awk -v name='$(PROJECT_NAME)' '$$1 == name {print "\t • " $$1}'

start-dependencies: ### Starts the optional development container in the background (builds the image if missing)
	$(call VALIDATE_CONTAINER_ENGINE)
	@if $(CONTAINER_RUNNING); then \
		echo "$(PROJECT_NAME) is up and running. Nothing to do here..."; \
	else \
		$(MAKE) --no-print-directory _start-dev; \
	fi

# Engine-specific start. Called only when the container is not running.
_start-dev:
	$(call ANNOUNCEMENT,Starting $(PROJECT_NAME) with $(CONTAINER_ENGINE)...)
ifeq ($(CONTAINER_ENGINE),docker)
	@$(COMPOSE) up -d
else
	@# Build the image only when it is missing, as Compose does.
	@$(CONTAINER_CLI) image inspect $(DEV_IMAGE) >/dev/null 2>&1 || $(CONTAINER_CLI) build \
		-f docker/Dev.Dockerfile \
		--build-arg PYTHON_VERSION=$(PYTHON_VERSION) \
		-t $(DEV_IMAGE) \
		.
	@# A stopped container with the same name blocks a new one.
	@$(CONTAINER_CLI) rm -f $(PROJECT_NAME) >/dev/null 2>&1 || true
	@$(CONTAINER_CLI) run -d \
		--name $(PROJECT_NAME) \
		--user "$(_EXEC_USER)" \
		-v "$(CURDIR):/usr/src/app" \
		-w /usr/src/app \
		-p 127.0.0.1:$(PORT):$(APP_PORT) \
		$(if $(CONTAINER_MEMORY),--memory $(CONTAINER_MEMORY)) \
		$(DEV_IMAGE) >/dev/null
endif

stop-dependencies: ### Stops and removes the development container
	$(call VALIDATE_CONTAINER_ENGINE)
ifeq ($(CONTAINER_ENGINE),docker)
	@$(COMPOSE) down
else
	@$(CONTAINER_CLI) rm -f $(PROJECT_NAME) >/dev/null 2>&1 || true
endif

rebuild-dev: ### Rebuilds the development image from scratch. Stop the container first
	$(call VALIDATE_CONTAINER_ENGINE)
	@if $(CONTAINER_RUNNING); then \
		echo "$(PROJECT_NAME) is running. Run: make stop-dependencies"; exit 1; fi
	$(call ANNOUNCEMENT,Rebuilding the development image...)
	@$(CONTAINER_CLI) image rm -f $(DEV_IMAGE) >/dev/null 2>&1 || true
ifeq ($(CONTAINER_ENGINE),docker)
	@$(COMPOSE) build --no-cache
else
	$(call BUILD_DEV_IMAGE,--no-cache)
endif

enter-container: ### Opens a bash shell in the development container
	$(REQUIRE_UP)
	@$(call _EXEC_CMD,$(PROJECT_NAME),bash)

show-container-logs: ### Continuously shows the development container logs
	$(REQUIRE_UP)
	@$(CONTAINER_CLI) logs -f $(PROJECT_NAME)

all: fetch normalize pipeline ### Fetches from DRE and runs the whole pipeline (AS_OF=YYYY-MM-DD, ~1 req/s)
offline: import pipeline ### Runs the whole pipeline from datasets/snapshots/<AS_OF>, without network
pipeline: references lean check analyze report ### Runs references, lean, check, analyze, and report

fetch: ### Fetches the nine codes from DRE (~1 request/second; AS_OF=YYYY-MM-DD)
	$(call RUN,$(PY) -m ptlaw fetch --as-of $(AS_OF))

catalog: ### Fetches the DRE catalog of consolidated acts
	$(call RUN,$(PY) -m ptlaw catalog)

normalize: ### Normalizes fetched DRE texts into the SQLite database (AS_OF=YYYY-MM-DD)
	$(call RUN,$(PY) -m ptlaw normalize --as-of $(AS_OF))

import: ### Imports datasets/snapshots/<AS_OF> into the SQLite database
	$(call RUN,$(PY) -m ptlaw import --as-of $(AS_OF))

export: ### Exports the SQLite database to datasets/snapshots/<AS_OF>
	$(call RUN,$(PY) -m ptlaw export --as-of $(AS_OF))

references: ### Extracts and resolves cross-references in the database
	$(call RUN,$(PY) -m ptlaw references)

lean: ### Generates Lean 4 verification files from the database
	$(call RUN,$(PY) -m ptlaw lean)

check: ### Runs lake build, source guard, and axiom audit of the generated Lean
	$(call RUN,$(PY) scripts/check_lean.py)

# Opt-in, not part of `check`: the regressions `ptlaw diff OLD NEW` reports, recomputed by the
# kernel from both days' trees, in the instruments that changed. Writes build/lean-diff.
lean-diff: ### Kernel-checks the regressions of ptlaw diff OLD NEW (OLD=old.sqlite NEW=new.sqlite)
	$(if $(and $(OLD),$(NEW)),,$(error Give the two databases: make lean-diff OLD=old.sqlite NEW=new.sqlite))
	$(call RUN,$(PY) -m ptlaw lean --diff "$(OLD)" "$(NEW)" --out build/lean-diff && $(PY) scripts/check_lean.py --diff build/lean-diff)

analyze: ### Classifies references and writes findings to the database
	$(call RUN,$(PY) -m ptlaw analyze)

report: ### Generates reports/<AS_OF>/ from the database
	$(call RUN,$(PY) -m ptlaw report)

crosscheck: ### Compares defect candidates against the acts as published on DRE
	$(call RUN,$(PY) -m ptlaw crosscheck)

# The verdicts in scripts/make_reviews.py belong to snapshot 2026-12-10.
reviews: crosscheck ### Cross-checks candidates against DRE, records verdicts, and re-classifies
	$(call RUN,$(PY) scripts/make_reviews.py)
	$(call RUN,$(PY) -m ptlaw analyze)
	$(call RUN,$(PY) -m ptlaw report)

fixtures: ### Rebuilds the test fixtures under datasets/fixtures/
	$(call RUN,$(PY) scripts/make_fixtures.py)

# The web pages, from the committed reports and readings: build/site.
site: ### Builds the web pages from committed reports into build/site
	$(call RUN,$(PY) scripts/make_site.py --as-of $(AS_OF))

# README.md does not rebuild itself: run this when readings are merged, and commit the result.
readme: ### Rewrites the progress bar at the top of README.md from the committed reports and readings
	$(call RUN,$(PY) scripts/make_site.py --as-of $(AS_OF) --readme)

# The portal reads the database, so it needs `make import references` first (a few seconds).
# PORTAL_ARGS takes --service-url URL [--ask] once portal/worker is deployed, and --index to
# let search engines index the pages (off by default).
portal: ### Builds the reading portal to PORTAL_OUT (needs make import references; takes PORTAL_ARGS)
	$(call RUN,$(PY) portal/build.py --as-of $(AS_OF) --out $(PORTAL_OUT) $(PORTAL_ARGS))

# Every consolidated diploma in the raw cache (after `python3 -m ptlaw fetch --all`), not only
# the nine codes. It runs in a copy of the repository, so that the committed data of the nine
# codes stays as it is; only the report comes back, as reports/<as-of>-all/report.json.gz.
full-pipeline: ### Runs references, Lean check, analyze, and report inside FULL and writes report.json.gz
	$(call RUN,cd "$(FULL)" && $(PY) -m ptlaw references && $(PY) -m ptlaw lean && $(PY) scripts/check_lean.py && $(PY) -m ptlaw analyze && $(PY) -m ptlaw report)
	$(call RUN,mkdir -p "reports/$(AS_OF)-all" && gzip -9nc "$(FULL)/reports/$(AS_OF)/report.json" > "reports/$(AS_OF)-all/report.json.gz")

full: ### Runs the whole-corpus pipeline on the raw cache in FULL (after ptlaw fetch --all)
	$(call RUN,root="$$PWD"; mkdir -p "$(FULL)" && rsync -a --delete --exclude /.git --exclude /.env --exclude /data --exclude /build --exclude .lake --exclude __pycache__ ./ "$(FULL)/" && (cd "$(FULL)" && PTLAW_DATA_DIR="$$root/data" $(PY) -m ptlaw normalize --all --as-of $(AS_OF)))
	$(MAKE) full-pipeline FULL="$(FULL)" AS_OF="$(AS_OF)" PY="$(PY)" USE_CONTAINER="$(USE_CONTAINER)"

full-export: ### Exports the full database in FULL to FULL_SNAPSHOT for make full-offline
	$(call RUN,full="$(FULL)"; if [ "$${full#/}" = "$$full" ]; then full="$$PWD/$$full"; fi; snap="$(FULL_SNAPSHOT)"; if [ "$${snap#/}" = "$$snap" ]; then snap="$$PWD/$$snap"; fi; PTLAW_BUILD_DIR="$$full/build" $(PY) -m ptlaw export --as-of $(AS_OF) --dir "$$snap")

full-offline: ### Runs the whole-corpus pipeline from FULL_SNAPSHOT or SNAPSHOT_URL, without DRE
	$(call RUN,snap="$(FULL_SNAPSHOT)"; if [ "$${snap#/}" = "$$snap" ]; then snap="$$PWD/$$snap"; fi; mkdir -p "$(FULL)" && rsync -a --delete --exclude /.git --exclude /.env --exclude /data --exclude /build --exclude .lake --exclude __pycache__ ./ "$(FULL)/" && (cd "$(FULL)" && $(PY) -m ptlaw import --as-of $(AS_OF) --dir "$$snap" $(if $(SNAPSHOT_URL),--url "$(SNAPSHOT_URL)")))
	$(MAKE) full-pipeline FULL="$(FULL)" AS_OF="$(AS_OF)" PY="$(PY)" USE_CONTAINER="$(USE_CONTAINER)"

test: ### Checks citations in the saved codes and runs fixture tests offline (includes Lean if lake is installed)
	$(call RUN,$(PY) -m unittest discover -s tests -t .)

clean: ### Removes generated build artifacts (build/, .lake/)
	$(call RUN,rm -rf build .lake)
