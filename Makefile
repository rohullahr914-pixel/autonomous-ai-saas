.PHONY: install test lint security migrate deploy down logs

install:
	python -m pip install -e ".[dev]"

test:
	pytest

lint:
	ruff check .
	python -m compileall apps packages migrations scripts

security:
	bandit -r apps packages scripts

migrate:
	alembic upgrade head

deploy:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f --tail=200

