# Naruto D20 Techniques Database

A Django web application for browsing and filtering Naruto D20 tabletop RPG techniques. The app displays techniques extracted from the NarutoD20 Redux PDF with a single-page interface featuring real-time filtering, sorting, and AJAX-based detail views.

## Features

- **Comprehensive Database** - Complete database of Fuinjutsu, Taijutsu, Ninjutsu, Genjutsu, Chakra Control, Clone Techniques, and Training techniques, plus clan-specific Hijutsu and Kinjutsu
- **Real-time Filtering** - Filter by type, subtype, rank, and search by name
- **AJAX Detail Views** - Click any technique to view full details without page reload
- **Sortable Columns** - Sort by name, type, subtype, rank, or complexity
- **Responsive UI** - Split-pane interface with technique list and detail panel

## Quick Start

### Option 1: Docker (Recommended)

The easiest way to get started is with Docker. Choose development or production setup:

#### Development Setup (with hot-reload)
```bash
# 1. Copy environment template
cp .env.example .env

# 2. Start development environment
docker-compose -f docker-compose.dev.yml up --build

# 3. Access at http://localhost:8000
# Code changes automatically reload - no rebuild needed!
```

**Features**:
- 🚀 Hot-reload: changes reflect in <1 second
- ⚡ Fast startup: <10 seconds
- 🔧 No nginx/SSL complexity
- 📦 PostgreSQL database included

#### Production Setup (with nginx + SSL)
```bash
# 1. Copy and configure environment
cp .env.example .env
# Edit .env: Set DEBUG=False, configure SECRET_KEY, etc.

# 2. Start production stack
docker-compose up -d

# 3. Access at http://localhost
```

**Features**:
- 🔒 nginx reverse proxy
- 🚀 Gunicorn WSGI server
- 📦 PostgreSQL 16 database
- 🔧 Static file serving via nginx

### Option 2: Local Development (without Docker)

#### Prerequisites

- Python 3.13+
- `uv` package manager
- PostgreSQL (or use SQLite for development)

#### Installation

1. Clone the repository:
```bash
git clone https://github.com/joel-fmjr/narutod20_db.git
cd techniques_db
```

2. Install dependencies and activate virtual environment:
```bash
uv sync
source .venv/bin/activate
```

3. Run migrations:
```bash
python manage.py migrate
```

4. Load technique data:
```bash
python manage.py load_techniques --all
```

5. Start the development server:
```bash
python manage.py runserver
```

6. Open http://localhost:8000 in your browser

## Data Pipeline

The project uses a three-stage data pipeline to extract, parse, and load technique data:

### 1. Extract from PDF

Extract technique sections from the NarutoD20 Redux PDF to markdown:

```bash
# Extract specific technique type
python manage.py extract_pdf --type fuinjutsu

# Extract all technique types
python manage.py extract_pdf --all

# Extract custom page range
python manage.py extract_pdf --pages 104-105 --output custom.md
```

**Available types**: `fuinjutsu`, `taijutsu`, `ninjutsu`, `genjutsu`, `chakra_control`, `training`, `people_org_hijutsu_kinjutsu`, `special_styles_and_schools`, `hijutsu_kinjutsu`, `lost_hijutsu_kinjutsu`, `people_org_hijutsu_kinjutsu`

### 2. Parse Markdown to JSON

Parse extracted markdown and convert to structured JSON:

```bash
# Process specific technique type
python manage.py update_techniques --type fuinjutsu

# Process all types
python manage.py update_techniques --type all

# Process and auto-load into database
python manage.py update_techniques --type fuinjutsu --load

# Show statistics about parsed data
python manage.py update_techniques --type fuinjutsu --stats
```

### 3. Load into Database

Import JSON data into the Django database:

```bash
# Load specific file
python manage.py load_techniques fuinjutsu_updated.json

# Load all updated JSON files
python manage.py load_techniques --all
```

### Complete Workflow

Update all techniques from PDF to database in one command:

```bash
# Extract all -> Parse all -> Load all
python manage.py extract_pdf --all
python manage.py update_techniques --type all --load
```

## Feats Pipeline

Feats are managed separately from techniques with their own two-stage pipeline.

### 1. Parse Feat Markdown to JSON

```bash
# Parse a specific feat type
python manage.py update_feats --type general_feats

# Parse all feat types
python manage.py update_feats --type all
```

**Available types**: `general_feats`, `first_level_feats`, `technique_feats`, `weaponry_feats`, `meta_chakra_feats`, `class_based_feats`, `item_creation_feats`, `clan_feats`, `d20_modern`

### 2. Load Feats into Database

```bash
# Load a specific feat JSON file
python manage.py load_feats general_feats.json

# Load all feat JSON files (also rebuilds structured prerequisites)
python manage.py load_feats --all
```

## Project Structure

```
techniques_db/
├── techniques/                 # Main Django app
│   ├── models.py              # Technique data model
│   ├── views.py               # List and detail views
│   ├── urls.py                # URL routing
│   │
│   ├── services/              # Service layer (business logic)
│   │   ├── parsers.py         # Base parser class
│   │   ├── fuinjutsu_parser.py
│   │   ├── taijutsu_parser.py
│   │   ├── ninjutsu_parser.py
│   │   ├── genjutsu_parser.py
│   │   ├── chakra_control_parser.py
│   │   ├── training_parser.py
│   │   ├── hijutsu_kinjutsu_parser.py
│   │   ├── lost_hijutsu_kinjutsu_parser.py
│   │   └── pdf_extractor.py   # PDF extraction service
│   │
│   ├── management/
│   │   └── commands/          # Management commands
│   │       ├── extract_pdf.py
│   │       ├── update_techniques.py
│   │       └── load_techniques.py
│   │
│   └── templates/
│       └── techniques/
│           └── technique_list.html
│
├── data_sources/              # Data pipeline files
│   ├── pdf/                   # Source PDF files
│   ├── extracted/             # Extracted markdown (intermediate)
│   └── json/                  # Processed JSON (ready for import)
│
├── naruto_techniques/         # Django project settings
│   ├── settings.py
│   └── urls.py
│
└── manage.py
```

## Architecture

### Service Layer

The project follows Django best practices with a dedicated service layer for business logic:

- **Base Parser** (`parsers.py`) - Shared parsing utilities and abstract base class
- **Type-Specific Parsers** - Each technique type has its own parser with specialized logic
- **PDF Extractor** - Encapsulates docling integration for PDF extraction

Services can be used programmatically:

```python
from apps.techniques.services.fuinjutsu_parser import FuinjutsuParser

parser = FuinjutsuParser()
techniques = parser.parse_from_markdown('data_sources/extracted/fuinjutsu.md')
json_data = parser.convert_to_json(techniques)
```

### Data Model

The `Technique` model uses Python attribute names that differ from database column names to avoid shadowing Python built-ins:

- `technique_type` (Python) → `type` (database column)
- `range_value` (Python) → `range` (database column)
- `save_value` (Python) → `save` (database column)

Example query:
```python
from apps.techniques.models import Technique

# Filter techniques
ninjutsu = Technique.objects.filter(technique_type='Ninjutsu')
fire_techniques = Technique.objects.filter(tags__contains=['Fire'])
high_rank = Technique.objects.filter(rank__gte=10)
```

### Frontend

- **Split-pane UI** - Technique list on left, details on right
- **Vanilla JavaScript** - No framework dependencies
- **AJAX Loading** - Details loaded via `/api/technique/<id>/` endpoint
- **URL Parameters** - Filtering and sorting preserved in URL

Supported URL parameters:
- `?type=<type>` - Filter by technique type
- `?subtype=<subtype>` - Filter by subtype
- `?rank=<letter>` - Filter by rank letter (A-E, S)
- `?search=<name>` - Search by technique name
- `?order_by=<field>` - Sort field (name, type, subtype, rank, complexity)
- `?direction=<asc|desc>` - Sort direction

## Docker Deployment

The project includes Docker support for both development and production environments.

### Development Environment

**Best for**: Local development with hot-reload

```bash
# Start development environment
docker-compose -f docker-compose.dev.yml up

# Run management commands
docker-compose -f docker-compose.dev.yml exec web python manage.py <command>

# Stop environment
docker-compose -f docker-compose.dev.yml down
```

**Key Features**:
- Code changes automatically reload (no rebuild needed)
- Django development server with debug mode
- Direct access on port 8000
- PostgreSQL database with persistence
- Fast startup (~8 seconds)

**Complete Documentation**: See [DOCKER_DEV_SETUP_SUMMARY.md](DOCKER_DEV_SETUP_SUMMARY.md)

### Production Environment

**Best for**: Production deployment with nginx, SSL, and Gunicorn

```bash
# Start production stack
docker-compose up -d

# Run management commands
docker-compose exec web python manage.py <command>

# View logs
docker-compose logs -f

# Stop production stack
docker-compose down
```

**Key Features**:
- nginx reverse proxy and static file serving
- Gunicorn WSGI server (3 workers)
- SSL/HTTPS support with certbot
- PostgreSQL 16 database
- Production-optimized settings

**Complete Documentation**: See [DOCKER_SETUP_SUMMARY.md](DOCKER_SETUP_SUMMARY.md)

### Docker vs Local Development

| Feature | Docker Dev | Docker Production | Local (no Docker) |
|---------|-----------|-------------------|-------------------|
| **Setup Time** | ~1 minute | ~2 minutes | ~5 minutes |
| **Dependencies** | Docker only | Docker only | Python, PostgreSQL, etc. |
| **Hot-reload** | ✅ Yes | ❌ No (rebuild needed) | ✅ Yes |
| **Database** | PostgreSQL | PostgreSQL | SQLite or PostgreSQL |
| **Port** | 8000 | 80/443 | 8000 |
| **SSL/HTTPS** | ❌ No | ✅ Yes | ❌ No |
| **Best For** | Daily development | Production deployment | Quick testing |

## Development

### Running Tests

```bash
# Local development
python manage.py test

# Docker development
docker-compose -f docker-compose.dev.yml exec web python manage.py test

# Docker production
docker-compose exec web python manage.py test
```

### Database Migrations

After modifying models:

```bash
# Local development
python manage.py makemigrations
python manage.py migrate

# Docker development
docker-compose -f docker-compose.dev.yml exec web python manage.py makemigrations
docker-compose -f docker-compose.dev.yml exec web python manage.py migrate

# Docker production
docker-compose exec web python manage.py makemigrations
docker-compose exec web python manage.py migrate
```

### Django Shell

Access the Django shell for data exploration:

```bash
# Local development
python manage.py shell

# Docker development
docker-compose -f docker-compose.dev.yml exec web python manage.py shell

# Docker production
docker-compose exec web python manage.py shell
```

Example session:
```python
from apps.techniques.models import Technique

# Count techniques by type
for tech_type in ['Fuinjutsu', 'Taijutsu', 'Ninjutsu', 'Genjutsu',
                   'Chakra Control', 'Training', 'Hachimon Tonkou']:
    count = Technique.objects.filter(technique_type=tech_type).count()
    print(f"{tech_type}: {count}")

# Get S-rank techniques
s_rank = Technique.objects.filter(complexity='S')
for tech in s_rank:
    print(f"{tech.name} - {tech.technique_type}")
```

### Adding a New Technique Type

1. Create parser in `techniques/services/`:
```python
from .taijutsu_parser import TaijutsuParser

class NewTypeParser(TaijutsuParser):
    def __init__(self):
        self.technique_type = 'New Type'
```

2. Add to `PARSER_MAP` in `update_techniques.py`:
```python
PARSER_MAP = {
    # ...
    'new_type': 'techniques.services.new_type_parser.NewTypeParser',
}
```

3. Add page range to `extract_pdf.py`:
```python
TECHNIQUE_PAGE_RANGES = {
    # ...
    'new_type': (START_PAGE, END_PAGE),
}
```

4. Run the pipeline:
```bash
python manage.py extract_pdf --type new_type
python manage.py update_techniques --type new_type --load
```

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Data Source

Technique data extracted from **NarutoD20 Redux PDF** using the docling library.

## License

This project is for educational and personal use. The Naruto D20 system and associated content are property of their respective owners.

## Acknowledgments

- NarutoD20 Redux system creators
- Django framework
- Docling library for PDF extraction
