.PHONY: run test lint format css seed migrate

run:
	python manage.py runserver 0.0.0.0:8000

css:
	npm run build:css

migrate:
	python manage.py makemigrations
	python manage.py migrate

seed:
	python manage.py seed_feira

test:
	pytest

lint:
	flake8 .
	black --check . --config pyproject.toml
	isort --check-only . --settings-file pyproject.toml

format:
	black . --config pyproject.toml
	isort . --settings-file pyproject.toml
