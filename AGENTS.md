# Repository Guidelines

## Project Structure & Module Organization

This is a Django REST API for Naruto D20 data. Project settings, URL routing, ASGI/WSGI entry points, and API router setup live in `naruto_techniques/`. Domain code is grouped under `apps/`: `apps/techniques/` contains technique models, filters, serializers, viewsets, parser services, management commands, templates, and tests; `apps/feats/` mirrors that structure for feats; `apps/core/` holds shared services, pagination, and base Django app code. Source data is stored in `data_sources/extracted/` as markdown and `data_sources/json/` as import-ready JSON. Deployment and local runtime files include `Dockerfile*`, `docker-compose*.yml`, `gunicorn.conf.py`, and `nginx/`.

## Build, Test, and Development Commands

- `uv sync`: install Python dependencies into `.venv`.
- `.venv/bin/python manage.py migrate`: apply database migrations.
- `.venv/bin/python manage.py runserver`: run the local API at `http://localhost:8000`.
- `docker-compose -f docker-compose.dev.yml up --build`: start the hot-reload development stack with PostgreSQL.
- `.venv/bin/python manage.py load_techniques --all`: load all technique JSON data.
- `.venv/bin/python manage.py update_techniques --type all --load`: parse extracted markdown, regenerate JSON, and load it.
- `DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py test`: run tests without PostgreSQL or Redis.

## Coding Style & Naming Conventions

Use Python 3.13+ and Django conventions. Format Python with `blue` and sort imports with `isort`; both are listed in the `dev` dependency group. Keep indentation at 4 spaces. Use `snake_case` for modules, functions, variables, and management command options. Use `PascalCase` for Django models, serializers, filters, viewsets, and test classes. Keep parser-specific logic in `apps/*/services/`, API-specific logic in `apps/*/api/`, and shared behavior in `apps/core/`.

## Testing Guidelines

Tests use Django `TestCase` and DRF test utilities. Place tests under each app’s `tests/` package and name files `test_*.py`. Prefer factories from existing test helpers, such as `apps/techniques/tests/factories.py`, instead of duplicating model setup. Add regression tests for filtering, serialization, parser behavior, migrations, and management commands when changing those areas.

## Commit & Pull Request Guidelines

Git history uses concise Conventional Commit-style prefixes, including `feat:`, `fix:`, and `refactor:`. Follow that pattern, for example `fix: correct feat prerequisite parsing`. Pull requests should include a short behavior summary, test commands run, linked issues when available, migration notes for model changes, and screenshots only for template/UI changes.

## Security & Configuration Tips

Copy `.env.example` to `.env` for local configuration. Do not commit `.env`, secrets, database dumps, or generated private media. Use `settings_test.py` for local tests to avoid depending on Redis or PostgreSQL.
