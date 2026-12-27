# Naruto D20 Techniques Database

Django REST API for browsing and filtering Naruto D20 tabletop RPG techniques extracted from the NarutoD20 Redux PDF. A separate React/Next.js frontend on Vercel consumes this API.

## Features

- **Techniques** - Fuinjutsu, Taijutsu, Ninjutsu, Genjutsu, Chakra Control, Clone Techniques, Training, Hijutsu, Kinjutsu, and Community Compendium techniques
- **Feats** - General, Weaponry, Technique, Meta-Chakra, Class-Based, Item Creation, and Clan feats, plus the Community Compendium
- **Filtering** - Filter by type, subtype, rank, complexity, cost, and search by name
- **Sorting** - Sort by name, type, subtype, rank, or complexity

## Quick Start

### Option 1: Docker (Recommended)

```bash
# 1. Copy environment template
cp .env.example .env

# 2. Start development environment
docker-compose -f docker-compose.dev.yml up --build

# 3. Access at http://localhost:8000
# Code changes automatically reload - no rebuild needed!
```

**Features**:
- Hot-reload: changes reflect in <1 second
- Fast startup: <10 seconds
- PostgreSQL database included

### Option 2: Local Development (without Docker)

#### Prerequisites

- Python 3.13+
- `uv` package manager
- PostgreSQL (or use SQLite for development)

#### Installation

1. Clone the repository:
```bash
git clone https://github.com/joel-fmjr/narutod20_db.git
cd narutod20_db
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

6. API available at http://localhost:8000/api/ — docs at http://localhost:8000/api/docs/

## Profiling

Silk records each request with its SQL, and Zeal logs N+1 queries. Both live in
the `dev` group and only run with `settings_profile`, against a separate copy of
the development database. Stop the `web` container before copying, because
PostgreSQL refuses to copy a database in use.

```bash
docker compose -f docker-compose.dev.yml up -d db
docker compose -f docker-compose.dev.yml exec db \
  psql -U naruto -d postgres -c "CREATE DATABASE naruto_profile TEMPLATE naruto_techniques"

export DJANGO_SETTINGS_MODULE=naruto_techniques.settings_profile
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver 8011   # then open http://localhost:8011/silk/
```

Time every search and count its queries, with the tools off so they do not
inflate the results:

```bash
PROFILE_TOOLS=false DEBUG=false .venv/bin/python scripts/profile_api.py
```

## Data Pipeline

The project uses a three-stage data pipeline to extract, parse, and load technique data:

### 1. Extract from PDF (optional)

Keep local copies in the Git-ignored directory `data_sources/pdf/` as
`narutod20_redux.pdf` and `community_compendium.pdf`. Tests and JSON generation
read the tracked Markdown and require neither PDF. Use a separate output path
for raw extraction to avoid overwriting reviewed text and page markers.

Extract technique sections from the NarutoD20 Redux PDF to markdown. The PDF path defaults to `data_sources/pdf/narutod20_redux.pdf` and can be overridden with the `NARUTOD20_PDF_PATH` environment variable:

```bash
# Override PDF path via env var
export NARUTOD20_PDF_PATH=/path/to/narutod20_redux.pdf

# Extract specific technique type
python manage.py extract_pdf --type fuinjutsu --output data_sources/pdf/fuinjutsu.md

# Extract custom page range
python manage.py extract_pdf --pages 104-105 --output custom.md
```

**Available types**: `chakra_control`, `fuinjutsu`, `genjutsu`, `ninjutsu`, `taijutsu`, `training`, `special_styles_and_schools`, `hijutsu_kinjutsu`, `lost_hijutsu_kinjutsu`, `people_org_hijutsu_kinjutsu`, `clone_techniques`, `clan_techniques`, `relic_techniques`, `epic_techniques`, `general_feats`, `first_level_feats`, `weaponry_feats`, `technique_feats`, `meta_chakra_feats`, `class_based_feats`, `item_creation_feats`, `clan_feats`

### 2. Parse Markdown to JSON

Use `<!-- page: 149 -->` to mark a page in either book. The latest marker
before a technique heading determines its page, even when its description
continues on another page or references another technique. Generation stops
before writing JSON if a technique has no valid page. Loading legacy JSON
without a valid page warns and preserves any existing database page.

The `people_org_hijutsu_kinjutsu` command option reads and writes the
`clan_org_hijutsu_kinjutsu` files.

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

### 3. Preview and load techniques

The [technique catalog](apps/techniques/services/sources.py) associates each
command key with its book, parser, Markdown, JSON and optional Redux page
range. Both commands identify a technique by book and exact name. Identical
names in different books produce separate records. Reloading a technique
with a different time, area or cost updates the record in that book.

Within a Markdown file, the parser rejects repeated full names after
removing trailing type labels and comparing names in uppercase. The error
identifies the source and both pages. Across files in a single batch, the
importer rejects duplicate book/name pairs. Resolve conflicting entries
in the reviewed Markdown before publishing the batch.

A fixed-type source must declare its configured type in the heading or on
the first nonempty line below it. The Chakra Control source also accepts
`Chakra`. Subtypes, requirements and descriptors in the heading are kept.

For a `See` reference, generation looks within that file for a master entry
with subtype `*` and descriptor `*`. It tries the full name and the Japanese
and English names before a partial match. An ambiguous match stops generation
and lists the candidates. An unmatched reference keeps its original text.
Use `--skip-references` to inspect the entries without inheriting statistics.

```bash
# Validate Markdown without writing files or querying the database
python manage.py update_techniques --type all --dry-run

# Compare freshly generated records with the database, without writing
python manage.py update_techniques --type all --load --dry-run

# Generate JSON and persist that exact batch
python manage.py update_techniques --type all --load

# Preview or apply existing registered JSON
python manage.py load_techniques --all --dry-run
python manage.py load_techniques --all
python manage.py load_techniques fuinjutsu.json

# An unregistered filename requires an existing book slug
python manage.py load_techniques ./custom.json --source-book community-compendium --dry-run
```

- A bare filename resolves under `data_sources/json/techniques/`. Use
  `./` or an absolute path for an external file. Registered filenames
  always use their catalog book. The default file is `training.json`.
- Batch loading requires every registered JSON. Extra JSON files are
  ignored with a warning. The combined command imports generated records
  directly without reading stale files.
- The report counts new, updated and unchanged techniques. Unchanged
  rows keep their timestamps. Entries absent from the batch remain in
  the database. Validation stops at the first error with a nonzero exit
  code and a diagnostic, including in dry-run mode.
- Each database load uses one transaction for the whole batch. JSON
  generation stages files before replacement and restores previous files
  on handled publication or commit errors. A process crash during file
  replacement can still require regeneration from reviewed Markdown.
- The Docker development entrypoint exits if its optional import fails
  when `LOAD_DATA_ON_STARTUP=true`.

## Feats Pipeline

Each feat is identified by its source book and normalized name, so different
books and editions can define feats with the same name. The
[registered sources](apps/feats/services/sources.py) assign `d20_modern` to
**d20 Modern**, `community_compendium` to **Community Compendium** and the
other files to **Naruto d20 Redux v1.3**. The Compendium Markdown also keeps
the introductory sentence of each feat, which is not imported.

A source book can have a base book, editable in the Admin. Prerequisites are
looked up in the feat's own book, then along its chain of base books, and the
nearest match wins. The seeded chain is Community Compendium, Redux v1.3,
d20 Modern. Loading a supplement therefore never changes the links of its base
books. A name found only outside the chain stays as text and the import report
shows a warning.

### 1. Parse Feat Markdown to JSON

```bash
# Parse a specific feat type
python manage.py update_feats --type general_feats

# Parse all feat types
python manage.py update_feats --type all
```

**Available types**: `general_feats`, `first_level_feats`, `technique_feats`, `weaponry_feats`, `meta_chakra_feats`, `class_based_feats`, `item_creation_feats`, `clan_feats`, `d20_modern`, `community_compendium`

### 2. Load Feats into Database

```bash
# Load a specific feat JSON file
python manage.py load_feats general_feats.json

# Load an unregistered file into an existing source book
python manage.py load_feats path/to/new_feats.json --source-book community-compendium

# Preview a database import, then load all nine registered files
python manage.py load_feats --all --dry-run
python manage.py load_feats --all

# Validate generation alone, preview a combined import, or apply both
python manage.py update_feats --type all --dry-run
python manage.py update_feats --type all --load --dry-run
python manage.py update_feats --type all --load
```

Run migration `feats.0006_normalized_name` before loading. It reports IDs
for blank or conflicting names and stops before applying the unique constraint.
It also checks whether any stored links or requirements would be lost when
rebuilding from the original text, including repeated rows and manual changes.
Missing derived rows are safe to recreate. A clause over 255 characters or a
parsed number outside the supported integer range also stops the migration.

If the migration stops, review the reported feat IDs using the previous
version of the Admin. Preserve any manual information in the source text
and reconcile the affected rows before retrying. Avoid running the previous
bulk loader during this review because it replaces derived rows.

Migration `feats.0007_source_book_and_page` assigns a book to the 282 known
feats and keeps their IDs, links and requirements.

It also deletes up to 45 extraction errors from December 2025: 42 empty
headings and 3 copies with broken names. Each one is deleted only if it is
still empty, or still equal to the correct feat, and no other feat requires
it. Reversing the migration does not restore them. List an ID in the
variable below to keep it.

The migration stops without changing feats when it finds an unknown one or a
link that the chain cannot reach. The message lists the IDs. Run it again
with the missing books:

```bash
NARUTOD20_FEAT_SOURCE_BOOKS="123=d20-modern,124=naruto-d20-redux-v1-3" python manage.py migrate
```

`d20_modern.md` follows the d20 Modern SRD. Feats that the Redux replaces are
kept only in the Redux files. Feats from supplements stay at the top of the
file, without a page, because a marker applies to every heading after it.

Page is optional for Redux v1.3 and d20 Modern. Every other book must provide a
positive integer `page` in JSON or a `<!-- page: N -->` marker before the
heading in Markdown. Omitting a page keeps the stored value.

The feat `search` parameter matches names only. Use the prerequisite filters to
find feats by what they require.

The API returns `source_book` and `page` for each feat, and `source_book` for
each required feat. Filter with `source_book` or `source_book__in` using slugs.
`required_feat_id` selects one entry, while `required_feat_name` matches that
name in every book.

Names retain their spelling for display. Identity ignores case and collapses whitespace. Use `save()` when
changing a name, as bulk ORM writes bypass normalization.

- A full load requires all registered files and warns about ignored extras.
  Explicit single-file imports are supported. Duplicate names within a book
  abort the load. Omitted feats stay in the catalog.
- Every import resolves prerequisites against the entire resulting catalog.
  The original text drives links and typed requirements. Unclassified clauses
  remain free text. Admin edits also refresh the read-only derived rows.
- PostgreSQL serializes catalog writes, including Admin changes, with a
  transaction-scoped table lock. Ordinary reads remain available. Save a feat
  before calling `sync_feat_prerequisites(feat)`. The function now rereads
  persisted data and no longer accepts a cached lookup.
- The report counts new, updated and unchanged input feats and lists changes
  to links and requirements across the catalog. Unchanged rows keep their IDs
  and timestamps. Dry runs write neither files nor database records.
- Combined generation imports the fresh rows directly. A failed batch rolls
  back database changes and restores files on handled publication or commit
  errors. Regenerate after an abrupt interruption during file replacement.

## Project Structure

```
narutod20_db/
├── apps/
│   ├── core/                          # Shared utilities
│   │   ├── models.py                  # BaseModel, SourceBook
│   │   ├── serializers.py             # SourceBookSerializer
│   │   ├── pagination.py              # StandardResultsSetPagination
│   │   └── services/
│   │       ├── imports.py             # Batch files, reports and staged publication
│   │       └── pdf_extractor.py       # PDF extraction via docling
│   │
│   ├── techniques/                    # Techniques app
│   │   ├── models.py
│   │   ├── querysets.py
│   │   ├── constants.py               # COMPLEXITY_ORDER
│   │   ├── api/
│   │   │   ├── views.py               # TechniqueViewSet (ReadOnly)
│   │   │   ├── serializers.py
│   │   │   ├── filters.py
│   │   │   └── schema.py
│   │   ├── services/
│   │   │   ├── sources.py             # Book and parser for each source
│   │   │   ├── generation.py
│   │   │   ├── importer.py
│   │   │   ├── parser.py              # Fixed types and shared technique rules
│   │   │   ├── hijutsu_kinjutsu_parser.py
│   │   │   └── community_compendium_parser.py
│   │   └── management/commands/
│   │       ├── extract_pdf.py
│   │       ├── update_techniques.py
│   │       └── load_techniques.py
│   │
│   └── feats/                         # Feats app
│       ├── models.py
│       ├── api/
│       │   ├── views.py               # FeatViewSet (ReadOnly)
│       │   ├── serializers.py
│       │   └── filters.py
│       ├── services/
│       │   ├── sources.py
│       │   ├── generation.py
│       │   ├── importer.py
│       │   ├── feats_parser.py
│       │   └── prerequisites.py
│       └── management/commands/
│           ├── update_feats.py
│           └── load_feats.py
│
├── data_sources/
│   ├── pdf/                           # Source PDF files
│   ├── extracted/                     # Extracted markdown (intermediate)
│   └── json/                          # Processed JSON (ready for import)
│
├── naruto_techniques/                 # Django project settings
│   ├── settings.py
│   ├── settings_test.py
│   ├── urls.py
│   └── api_router.py
│
└── manage.py
```

## Architecture

### Service Layer

Each app reads its own reviewed Markdown. A parser returns JSON-ready
records in source order. The technique generator resolves references
within each source unless `--skip-references` is set, then prints optional
statistics. The importers validate each batch before publication.

The Python interface replaces the per-type parser imports and the old
`parse_from_markdown` and `convert_to_json` calls. For example, to inspect
a source before resolving references, use its configured parser.

```python
from apps.techniques.services.sources import SOURCES

source = next(item for item in SOURCES if item.key == 'fuinjutsu')
rows = source.parser.parse(source.markdown)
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
fire_techniques = Technique.objects.filter(descriptors__contains=['Fire'])
high_rank = Technique.objects.filter(rank__gte=10)
```

### Frontend

The frontend is a separate React/Next.js application deployed on Vercel that consumes this API.

Supported URL parameters:
- `?search=<name>` - Case-insensitive partial name match
- `?type=<type>` - Filter by technique type
- `?type__in=Ninjutsu,Taijutsu` - Multi-value type filter
- `?subtype=<subtype>` - Filter by subtype
- `?rank=<n>` / `?rank_min=<n>` / `?rank_max=<n>` - Integer rank filters
- `?complexity=<level>` - Exact complexity (E/D/C/B/A/S/SS/Epic)
- `?complexity_min=<level>` / `?complexity_max=<level>` - Complexity range
- `?cost=<n>` / `?cost_min=<n>` / `?cost_max=<n>` - Numeric cost filters
- `?ordering=complexity,-cost,name` - Sort by game progression, then descending numeric cost, then name
- `?ordering=source_book__name,-rank` - Group by book display name, then sort by descending rank
- `?order_by=rank&direction=desc` - Legacy single-field ordering
- `?page=<n>&page_size=<n>` - Pagination (default 25, max 100)

### Technique ordering and pagination

Use comma-separated fields in priority order. Supported fields are `id`,
`name`, `type`, `subtype`, `rank`, `complexity`, `cost`, `learn_dc` and
`source_book__name`.
Prefix a field with `-` to reverse it. Unknown fields are ignored and the
first occurrence of a repeated field wins. A nonempty legacy `order_by`
takes priority and accepts one of the same fields except `id`. Only
`direction=desc` reverses that field.

The default order is name, source book name and ID. The API appends any
missing tie-breakers after the requested fields, preserving their explicit
directions. This keeps page boundaries stable while the catalog is unchanged.

Complexity follows `E < D < C < B < A < S < SS < Epic`. Unknown or blank
levels and non-numeric costs sort last for their respective field in either
direction. The filter options endpoint omits blank levels and lists unknown
labels alphabetically after the known levels.

Numeric cost filters accept finite decimal values, including zero. They
exclude variable and blank costs. Invalid or non-finite filter values
return no matches.

## Docker

```bash
# Start
docker-compose -f docker-compose.dev.yml up

# Run management commands
docker-compose -f docker-compose.dev.yml exec web python manage.py <command>

# View logs
docker-compose -f docker-compose.dev.yml logs -f web

# Stop
docker-compose -f docker-compose.dev.yml down
```

## Development

### Running Tests

```bash
# Local
python manage.py test

# Docker
docker-compose -f docker-compose.dev.yml exec web python manage.py test
```

### Database Migrations

After modifying models:

```bash
# Local
python manage.py makemigrations
python manage.py migrate

# Docker
docker-compose -f docker-compose.dev.yml exec web python manage.py makemigrations
docker-compose -f docker-compose.dev.yml exec web python manage.py migrate
```

### Django Shell

Access the Django shell for data exploration:

```bash
# Local
python manage.py shell

# Docker
docker-compose -f docker-compose.dev.yml exec web python manage.py shell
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

### Adding a technique source or book

1. For a new book, seed a `SourceBook` with a unique slug and name before
   loading. Check that its rules fit the existing fields and complexity levels.
2. Choose the parser by Markdown format. Use `TechniqueParser('Ninjutsu')`
   for a fixed type, `HijutsuKinjutsuParser()` for entries with a dynamic
   first line or standalone references, or `CommunityCompendiumParser()`
   for the Compendium chapter format. Add a parser and representative tests
   when a new layout requires different rules.
3. Register the source in `SOURCES` in `apps/techniques/services/sources.py`.
   Use a distinct key and output filename for each source. For example,
   a supplement with fixed-type Ninjutsu entries could use this configuration.

```python
TechniqueSource(
    'supplement_ninjutsu',
    TechniqueParser('Ninjutsu'),
    pages=None,
    book='test-supplement',
    markdown_file='supplement/ninjutsu.md',
)
```

4. The default book is Redux. Use a page range for Redux extraction and
   `pages=None` for other books. Pass the new PDF explicitly to avoid
   extracting the default Redux book. Keep raw output separate from reviewed
   Markdown. The optional `stem` sets the output basename and the default input basename.

```bash
python manage.py extract_pdf data_sources/pdf/supplement.pdf --pages 8-12 --output data_sources/pdf/supplement-ninjutsu.md
```

5. Review the extracted Markdown and add page markers before saving the reviewed
   file at `data_sources/extracted/techniques/supplement/ninjutsu.md`.
   Preview generation, compare against the database, then load.

```bash
python manage.py update_techniques --type supplement_ninjutsu --stats --dry-run
python manage.py update_techniques --type supplement_ninjutsu --load --dry-run
python manage.py update_techniques --type supplement_ninjutsu --load
```

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Data Source

Technique and feat data extracted from **NarutoD20 Redux v1.3** using the docling library.

**NarutoD20 Redux** is a reformatting of the original NarutoD20 system:
- **Original system (Naruto D20: Scrolls of Knowledge)** — Design, editing, and copyright by **Frankto Vinneti**
- **Redux version** — Created by **Athildur**
- **Naruto** — All characters and the world of Naruto are copyright **Masashi Kishimoto**
- The NarutoD20 system is based on the **D20 Modern SRD** (© 2000 Wizards of the Coast, Inc.)

This project only indexes and exposes the game data for reference purposes. The NarutoD20 system is a free product — if you paid for it, you have been a victim of fraud. Visit the community at [www.narutod20.com](http://www.narutod20.com).

## License

The source code of this project is licensed under the MIT License — see [LICENSE](LICENSE) for details.

The game content (techniques, feats, and all related data) is the intellectual property of their respective authors (Frankto Vinneti, Athildur, Masashi Kishimoto) and is not covered by this license.

## Acknowledgments

- **Frankto Vinneti** — creator of the original NarutoD20 system
- **Athildur** — creator of the NarutoD20 Redux reformatting
- The NarutoD20 community — playtesters, proofreaders, and contributors
- Django & Django REST Framework
- Docling library for PDF extraction
