# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Django REST API for browsing and filtering Naruto D20 tabletop RPG techniques. The API serves 579+ techniques extracted from the NarutoD20 Redux PDF with advanced filtering, sorting, and pagination. A separate frontend (Vercel/React) consumes this API.

**Stack**: Django 6 + Django REST Framework + PostgreSQL
**Environment**: Docker-based development with hot-reload support
**API Docs**: `/api/docs/` (Swagger) · `/api/redoc/` (ReDoc) · `/api/schema/` (OpenAPI JSON)

## Development Commands

### Dependency Management
```bash
# Install dependencies using uv
uv pip install <package>

# Install Django (already installed)
uv pip install django
```

### Database Operations
```bash
# Create migrations after model changes
.venv/bin/python manage.py makemigrations

# Apply migrations
.venv/bin/python manage.py migrate

# Load technique data from JSON (single file)
.venv/bin/python manage.py load_techniques fuinjutsu.json

# Load all technique JSON files
.venv/bin/python manage.py load_techniques --all

# Access Django shell
.venv/bin/python manage.py shell
```

### Running the Application

#### Local Development (without Docker)
```bash
# Start development server
.venv/bin/python manage.py runserver

# Access at http://localhost:8000
```

#### Docker Development

The project includes Docker support for easy setup and deployment.

**Quick Start:**
```bash
# Build and start the application
docker-compose up --build

# Access at http://localhost:8000
```

**Common Docker Commands:**
```bash
# Start application in detached mode
docker-compose up -d

# Stop application
docker-compose down

# View logs
docker-compose logs -f web

# Run database migrations
docker-compose run --rm web migrate

# Create superuser
docker-compose run --rm web createsuperuser

# Access Django shell
docker-compose run --rm web shell

# Load all techniques
docker-compose run --rm web load_techniques --all

# Extract PDF data
docker-compose run --rm web extract_pdf --all

# Update techniques (parse and convert)
docker-compose run --rm web update_techniques --type all --load

# Update feats (parse markdown to JSON)
docker-compose run --rm web update_feats --type all

# Load all feats (also rebuilds structured prerequisites)
docker-compose run --rm web load_feats --all

# Access container shell
docker-compose run --rm web bash

# Rebuild containers after dependency changes
docker-compose up --build
```

**Docker Files:**
- `Dockerfile`: Application container definition
- `docker-compose.yml`: Service orchestration
- `docker-entrypoint.sh`: Container initialization script
- `.dockerignore`: Files excluded from Docker build
- `.env.example`: Environment variable template

**Environment Variables:**
Copy `.env.example` to `.env` and customize as needed:
```bash
cp .env.example .env
```

The following environment variables are used (via python-decouple):
- `DEBUG`: Enable/disable debug mode
- `SECRET_KEY`: Django secret key (keep secret in production)
- `ALLOWED_HOSTS`: Comma-separated list of allowed hosts
- `POSTGRES_DB`: PostgreSQL database name
- `POSTGRES_USER`: PostgreSQL username
- `POSTGRES_PASSWORD`: PostgreSQL password
- `POSTGRES_HOST`: PostgreSQL host (use 'db' for Docker, 'localhost' for local)
- `POSTGRES_PORT`: PostgreSQL port (default: 5432)

**Database Notes:**
- PostgreSQL 16 is used as the database (configured in `docker-compose.yml`)
- Database data persists in a Docker volume (`postgres_data`)
- The web service waits for PostgreSQL to be healthy before starting
- Migrations run automatically when the container starts

### Data Pipeline
The data pipeline uses a multi-stage architecture with management commands:

1. **Extract from PDF** - Extract technique sections from NarutoD20 Redux PDF to markdown:
```bash
# Extract specific technique type
.venv/bin/python manage.py extract_pdf --type fuinjutsu

# Extract all technique types
.venv/bin/python manage.py extract_pdf --all

# Extract custom page range
.venv/bin/python manage.py extract_pdf --pages 104-105 --output custom.md
```

2. **Parse and Convert** - Parse markdown and convert to JSON:
```bash
# Process specific technique type
.venv/bin/python manage.py update_techniques --type fuinjutsu

# Process all types
.venv/bin/python manage.py update_techniques --type all

# Process and auto-load into database (automatically resolves references)
.venv/bin/python manage.py update_techniques --type fuinjutsu --load

# Process without resolving references
.venv/bin/python manage.py update_techniques --type fuinjutsu --skip-references

# Show statistics
.venv/bin/python manage.py update_techniques --type fuinjutsu --stats
```

3. **Load into Database** - Import JSON data into Django database:
```bash
# Load specific file
.venv/bin/python manage.py load_techniques fuinjutsu.json

# Load all JSON files
.venv/bin/python manage.py load_techniques --all
```

#### Technique source books

- Existing technique rows are seeded to `Naruto d20 Redux v1.3`.
- Community Compendium source markdown lives at
  `data_sources/extracted/techniques/community_compendium/chapter-08-techniques.md`.
- Generate Compendium JSON with:
  `DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py update_techniques --type community_compendium`
- Load all technique JSON with:
  `DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py load_techniques --all`

**Note**: Reference resolution happens during step 2 (update_techniques), not during database loading. The JSON files contain complete stats after processing.

#### Page Backfill

Redux source book pages come from the page-marked markdown in the sibling
`naruto-rag` repo (not from this project's PDF extraction). The
`backfill_pages` command reads `chapter-09-techniques.md` and
`chapter-10-bloodlines-templates.md`, matches each technique by its normalized
Japanese name, and writes a `"page"` field into the Redux technique JSON files:

```bash
# Backfill the "page" field into data_sources/json/techniques/*.json
.venv/bin/python manage.py backfill_pages

# Preview matches without writing
.venv/bin/python manage.py backfill_pages --dry-run

# Point at a different markdown location
.venv/bin/python manage.py backfill_pages --source-dir /path/to/naruto-rag/markdown/redux
```

It is idempotent. Because Redux `update_techniques` regenerates JSON from the
PDF (and would drop `page`), **re-run `backfill_pages` after Redux
`update_techniques` runs**, then reload with `load_techniques`. Community
Compendium pages are versioned directly in
`data_sources/extracted/techniques/community_compendium/chapter-08-techniques.md`
and are preserved during `update_techniques --type community_compendium`. The 8
techniques the Redux source markdown mangles are covered by a hand-verified
override map inside the command.

#### Feats Pipeline
```bash
# Parse feat markdown to JSON (types: general_feats, weaponry_feats, d20_modern, etc.)
.venv/bin/python manage.py update_feats --type general_feats
.venv/bin/python manage.py update_feats --type all

# Load feat JSON into database (also rebuilds structured prerequisites)
.venv/bin/python manage.py load_feats feats.json
.venv/bin/python manage.py load_feats --all
```

## Architecture

### Model Field Name Conflicts
The `Technique` model uses Python attribute names that differ from database column names to avoid shadowing Python built-ins:

- `technique_type` (Python) → `type` (database column)
- `range_value` (Python) → `range` (database column)
- `save_value` (Python) → `save` (database column)

This is accomplished using the `db_column` parameter in model field definitions. When working with these fields:
- Use `technique_type`, `range_value`, `save_value` in Python code
- Filter/query using these names: `Technique.objects.filter(technique_type='Ninjutsu')`
- The database columns remain `type`, `range`, `save` for compatibility with the source JSON data

### Data Flow
1. **PDF Source** (`data_sources/pdf/narutod20_redux.pdf`): Source PDF with technique data
2. **Extraction Service** (`apps/core/services/pdf_extractor.py`): Extracts pages to markdown using docling
3. **Parser Services** (`apps/techniques/services/*_parser.py`): Parse markdown and convert to JSON
   - `fuinjutsu_parser.py`, `taijutsu_parser.py`, `ninjutsu_parser.py`, etc.
   - Base parser class in `apps/core/services/parsers.py` with shared parsing logic
4. **Management Commands** (`apps/techniques/management/commands/`):
   - `extract_pdf.py`: Extract PDF pages to markdown
   - `update_techniques.py`: Parse markdown, generate JSON (with automatic reference resolution), and optionally load into database
   - `load_techniques.py`: Load JSON into Django ORM
   - `backfill_pages.py`: Write the source-book `page` field into the technique JSON from the page-marked `naruto-rag` markdown
5. **Model** (`apps/techniques/models.py`): Technique model with indexed fields for filtering
6. **REST API** (`apps/techniques/api/`):
   - `views.py`: `TechniqueViewSet` (ReadOnly)
   - `serializers.py`: `TechniqueListSerializer` (lightweight) + `TechniqueSerializer` (full)
   - `filters.py`: Advanced filtering (complexity ordering, cost numeric cast, type/subtype in)
   - `schema.py`: OpenAPI schema decorators
7. **External Frontend**: Separate React/Next.js app on Vercel consumes the REST API

### Referenced Techniques
Many techniques in the source data only reference another technique (e.g., "See Godai Taigeki: Shodan Jutsu"). During JSON processing, `update_techniques` automatically:
- Identifies techniques with descriptions starting with "See <technique name>"
- Locates the referenced "master" technique (techniques with subtype "*" and descriptors ["*"])
- Copies all stat fields (rank, complexity, cost, range, etc.) from the referenced technique to the referencing technique in the JSON
- Preserves the original technique name, subtype, descriptors, and "See X" description for reference

This resolution happens at the JSON level during `update_techniques`, so the JSON files contain complete stats. Use `--skip-references` to disable this behavior if needed.

### API Filtering and Ordering
The REST API supports URL query parameters:
- `?search=<name>` - Case-insensitive partial name match
- `?type=<type>` - Filter by technique type (e.g. Ninjutsu)
- `?type__in=Ninjutsu,Taijutsu` - Multi-value type filter (case-insensitive)
- `?subtype=<subtype>` - Filter by subtype
- `?rank=<n>` / `?rank_min=<n>` / `?rank_max=<n>` - Integer rank filters
- `?complexity=<level>` - Exact complexity (E/D/C/B/A/S/SS/Epic)
- `?complexity_min=<level>` / `?complexity_max=<level>` - Complexity range (game order)
- `?cost=<n>` / `?cost_min=<n>` / `?cost_max=<n>` - Numeric cost filters
- `?order_by=<field>&direction=asc|desc` - Legacy ordering format
- `?ordering=<field>` or `?ordering=-<field>` - DRF ordering format
- `?page=<n>&page_size=<n>` - Pagination (default 25, max 100)

### Complexity Ordering
Complexity follows game progression order: **E < D < C < B < A < S < SS < Epic**
(not alphabetical). This is enforced in `apps/techniques/constants.py::COMPLEXITY_ORDER`.

## File Locations

### Data Sources
- `data_sources/pdf/`: Source PDF files
  - `narutod20_redux.pdf`: NarutoD20 Redux PDF
- `data_sources/extracted/`: Extracted markdown (intermediate)
  - `techniques/`: `fuinjutsu.md`, `taijutsu.md`, `ninjutsu.md`, etc.
  - `feats/`: `general_feats.md`, `weaponry_feats.md`, `d20_modern.md`, etc.
- `data_sources/json/`: Processed JSON (final for import)
  - `techniques/`: `fuinjutsu.json`, `taijutsu.json`, `ninjutsu.json`, etc.
  - `feats/`: `general_feats.json`, `weaponry_feats.json`, `d20_modern.json`, etc.

### Service Layer
- `techniques/services/`: Business logic for data processing
  - `parsers.py`: Base parser class and shared utilities
  - `fuinjutsu_parser.py`, `taijutsu_parser.py`, `ninjutsu_parser.py`, etc.: Type-specific parsers
  - `pdf_extractor.py`: PDF extraction using docling

### Management Commands
- `techniques/management/commands/`:
  - `extract_pdf.py`: Extract PDF to markdown
  - `update_techniques.py`: Parse markdown to JSON
  - `load_techniques.py`: Load JSON into database
  - `backfill_pages.py`: Backfill the `page` field into the technique JSON

### Django Apps
- `apps/core/models.py`: `BaseModel` (created_at, updated_at)
- `apps/core/pagination.py`: `StandardResultsSetPagination` (25 items, max 100)
- `apps/techniques/models.py`: `Technique` model with indexed fields
- `apps/techniques/querysets.py`: `TechniqueQuerySet` custom manager
- `apps/techniques/constants.py`: `COMPLEXITY_ORDER` shared constant
- `apps/techniques/admin.py`: `TechniqueAdmin` registration
- `apps/techniques/api/views.py`: `TechniqueViewSet` (ReadOnly)
- `apps/techniques/api/serializers.py`: List + Detail serializers
- `apps/techniques/api/filters.py`: `TechniqueFilter` + `TechniqueOrderingFilter`
- `apps/techniques/api/schema.py`: OpenAPI schema decorators
- `apps/feats/models.py`: `Feat`, `FeatPrerequisite`, `FeatRequirement` models
- `apps/feats/services/feats_parser.py`: `FeatsParser` — parses feat markdown to JSON
- `apps/feats/services/prerequisites.py`: `sync_feat_prerequisites` — rebuilds structured prerequisite rows from source text
- `apps/feats/management/commands/update_feats.py`: Parse feat markdown to JSON
- `apps/feats/management/commands/load_feats.py`: Load feat JSON into database (also calls `sync_feat_prerequisites`)
- `apps/feats/api/serializers.py`: `FeatSerializer` + `FeatPrerequisiteSerializer` + `FeatRequirementSerializer`
- `apps/feats/api/views.py`: `FeatViewSet` (ReadOnly)

### Django Configuration
- `naruto_techniques/settings.py`: Django settings (DB, DRF, logging)
- `naruto_techniques/settings_test.py`: Test settings (SQLite in-memory)
- `naruto_techniques/urls.py`: Root URL configuration
- `naruto_techniques/api_router.py`: DRF router (techniques + feats)
- `manage.py`: Django management script

### Tests
- `apps/techniques/tests/test_models.py`: Model unit tests
- `apps/techniques/tests/test_filters.py`: Filter logic tests (complexity, cost)
- `apps/techniques/tests/test_api.py`: API integration tests
- `apps/feats/tests/test_api.py`: Feats API tests
- `apps/feats/tests/test_parser.py`: Feats parser unit tests
- `apps/feats/tests/test_prerequisites.py`: Structured prerequisite parser/sync tests

### Documentation
- `docs/CLAUDE.md`: This file - project documentation for Claude Code
- `REORGANIZATION_PLAN.md`: Detailed plan for project restructuring

## Testing

```bash
# Run all tests locally (no Docker required — uses SQLite in-memory)
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test \
  .venv/bin/python manage.py test \
    apps.techniques.tests.test_models \
    apps.techniques.tests.test_filters \
    apps.techniques.tests.test_api \
    apps.feats.tests.test_api \
    apps.feats.tests.test_parser \
    apps.feats.tests.test_prerequisites \
    --verbosity=2

# Run tests via Docker (uses PostgreSQL)
docker-compose run --rm web python manage.py test \
  apps.techniques.tests.test_models \
  apps.techniques.tests.test_filters \
  apps.techniques.tests.test_api \
  apps.feats.tests.test_api \
  apps.feats.tests.test_parser \
  apps.feats.tests.test_prerequisites
```

## Database Schema

The PostgreSQL database contains:

**`techniques_technique`** table — indexed fields:
- `type` (technique_type in Python) — single + composite index
- `subtype` — single + composite index
- `rank` — single + composite index
- `complexity` — single + composite index
- `page` — nullable source-book page number (single index); populated by `backfill_pages`
- Composite: `(technique_type, rank)`, `(technique_type, complexity)`

**`feats_feat`** table — `name` index; fields: `name`, `prerequisite`, `benefit`, `special`, `normal`

**`feats_featprerequisite`** table — links a feat to another feat it requires; fields: `feat_id`, `required_feat_id`, `raw_text`, `order`; unique constraint on `(feat, required_feat)`

**`feats_featrequirement`** table — non-feat prerequisites (ability scores, BAB, skill ranks, etc.); fields: `feat_id`, `type` (skill_rank/ability_score/base_attack_bonus/chakra_pool/class_ability/class_level/character_level/bloodline/technique/feat_group/free_text), `name`, `value`, `raw_text`, `order`

JSON fields store arrays (e.g., `descriptors`) using Django's `JSONField`.

**Configuration**: All settings use python-decouple for environment-based configuration (`POSTGRES_*`, `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CONN_MAX_AGE`, `LOG_LEVEL`).
