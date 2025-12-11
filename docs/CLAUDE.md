# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Django web application for browsing and filtering Naruto D20 tabletop RPG techniques. The app displays 579 techniques extracted from the NarutoD20 Redux PDF with a single-page interface featuring real-time filtering, sorting, and AJAX-based detail views.

**Database**: PostgreSQL (configured via python-decouple)
**Environment**: Docker-based development with hot-reload support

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

**Note**: Reference resolution happens during step 2 (update_techniques), not during database loading. The JSON files contain complete stats after processing.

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
2. **Extraction Service** (`techniques/services/pdf_extractor.py`): Extracts pages to markdown using docling
3. **Parser Services** (`techniques/services/*_parser.py`): Parse markdown and convert to JSON
   - `fuinjutsu_parser.py`, `taijutsu_parser.py`, `ninjutsu_parser.py`, etc.
   - Base parser class with shared parsing logic
4. **Management Commands** (`techniques/management/commands/`):
   - `extract_pdf.py`: Extract PDF pages to markdown
   - `update_techniques.py`: Parse markdown, generate JSON (with automatic reference resolution), and optionally load into database
   - `load_techniques.py`: Load JSON into Django ORM
5. **Model** (`techniques/models.py`): Technique model with indexed fields for filtering
6. **Views** (`techniques/views.py`):
   - `technique_list`: Renders main page with filtered/sorted/paginated techniques
   - `technique_detail`: JSON API endpoint for AJAX detail requests
7. **Template** (`techniques/templates/techniques/technique_list.html`): Single-page app with split-pane UI

### Referenced Techniques
Many techniques in the source data only reference another technique (e.g., "See Godai Taigeki: Shodan Jutsu"). During JSON processing, `update_techniques` automatically:
- Identifies techniques with descriptions starting with "See <technique name>"
- Locates the referenced "master" technique (techniques with subtype "*" and descriptors ["*"])
- Copies all stat fields (rank, complexity, cost, range, etc.) from the referenced technique to the referencing technique in the JSON
- Preserves the original technique name, subtype, descriptors, and "See X" description for reference

This resolution happens at the JSON level during `update_techniques`, so the JSON files contain complete stats. Use `--skip-references` to disable this behavior if needed.

### Frontend Interaction
The template uses vanilla JavaScript to fetch technique details via AJAX when a technique is clicked. Details are displayed in the right pane without page reload. The `loadTechnique(id)` function calls `/api/technique/<id>/` and populates the detail panel.

### Filtering and Ordering
View supports URL parameters:
- `?type=<type>` - Filter by technique type
- `?subtype=<subtype>` - Filter by subtype
- `?rank=<letter>` - Filter by rank letter
- `?search=<name>` - Search by technique name
- `?order_by=<field>` - Sort field (name, type, subtype, rank, complexity)
- `?direction=<asc|desc>` - Sort direction

## File Locations

### Data Sources
- `data_sources/pdf/`: Source PDF files
  - `narutod20_redux.pdf`: NarutoD20 Redux PDF
- `data_sources/extracted/`: Extracted markdown (intermediate)
  - `fuinjutsu.md`, `taijutsu.md`, `ninjutsu.md`, etc.
- `data_sources/json/`: Processed JSON (final for import)
  - `fuinjutsu.json`, `taijutsu.json`, `ninjutsu.json`, etc.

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

### Django App
- `techniques/models.py`: Technique data model
- `techniques/views.py`: List and detail views
- `techniques/urls.py`: URL routing for the techniques app
- `techniques/templates/techniques/technique_list.html`: Main UI template

### Django Configuration
- `naruto_techniques/settings.py`: Django settings
- `naruto_techniques/urls.py`: Root URL configuration
- `manage.py`: Django management script

### Documentation
- `docs/CLAUDE.md`: This file - project documentation for Claude Code
- `REORGANIZATION_PLAN.md`: Detailed plan for project restructuring

## Database Schema

The PostgreSQL database contains a single `techniques` table with these indexed fields:
- `type` (technique_type in Python)
- `subtype`
- `rank`
- `complexity`

JSON fields store arrays (e.g., `tags`) using Django's JSONField.

**Configuration**: Database settings are managed via python-decouple in `naruto_techniques/settings.py`, allowing environment-based configuration without code changes.
