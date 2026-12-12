.PHONY: help up down test lint docker-test migrate seed ingest ingest-gtfs

help:
	@echo "Targets: up, down, test, lint, docker-test, migrate, seed, ingest, ingest-gtfs"

up:
	docker compose up --build

down:
	docker compose down

test:
	python -m pytest

lint:
	python -m ruff check .

docker-test:
	docker compose run --rm --no-deps api python -m pytest

migrate:
	docker compose run --rm db-init alembic upgrade head

seed:
	docker compose run --rm db-init python -m scripts.ingest_all --seed

ingest:
	docker compose run --rm db-init python -m scripts.ingest_all --seed --datatourisme --osm --max-pages 3

ingest-gtfs:
	docker compose run --rm db-init python -m scripts.ingest_all --gtfs-download
