.PHONY: help up down test lint

help:
	@echo "Targets: up, down, test, lint"

up:
	docker compose up --build

down:
	docker compose down

test:
	python -m pytest

lint:
	python -m ruff check .
