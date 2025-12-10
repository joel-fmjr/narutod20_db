# Django Project Reorganization Plan

## Current Issues

1. **Data pipeline scripts scattered in project root** - `update_*.py` files (6 files) are in the root directory instead of being part of the Django app
2. **Ambiguous data directory naming** - `data/` folder purpose unclear (not static files, not media files)
3. **No service layer** - Data processing logic embedded in standalone scripts
4. **Inconsistent structure** - Mix of standalone scripts and Django management commands

## Proposed Structure

```
naruto_techniques/
├── manage.py
├── db.sqlite3
├── naruto_techniques/          # Project config
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── techniques/                 # Main Django app
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── admin.py
│   │
│   ├── management/
│   │   └── commands/
│   │       ├── load_techniques.py      # ✓ Already exists
│   │       ├── extract_pdf.py          # NEW: Move extract_techniques.py logic here
│   │       └── update_techniques.py    # NEW: Unified command with --type flag
│   │
│   ├── services/                       # NEW: Service layer
│   │   ├── __init__.py
│   │   ├── parsers.py                  # Base parser classes
│   │   ├── fuinjutsu_parser.py         # Move logic from update_fuinjutsu.py
│   │   ├── taijutsu_parser.py          # Move logic from update_taijutsu.py
│   │   ├── ninjutsu_parser.py          # Move logic from update_ninjutsu.py
│   │   ├── genjutsu_parser.py          # Move logic from update_genjutsu.py
│   │   ├── chakra_control_parser.py    # Move logic from update_chakra_control.py
│   │   ├── training_parser.py          # Move logic from update_training.py
│   │   └── pdf_extractor.py            # Move logic from extract_techniques.py
│   │
│   ├── templates/
│   │   └── techniques/
│   │       └── technique_list.html
│   │
│   └── migrations/
│
├── data_sources/                       # NEW: Renamed from 'data/'
│   ├── pdf/                            # NEW: Source PDF files
│   │   └── narutod20_redux.pdf
│   ├── extracted/                      # Extracted markdown (intermediate)
│   │   ├── techniques_fuinjutsu_extracted.md
│   │   ├── techniques_taijutsu_extracted.md
│   │   └── ...
│   └── json/                           # Processed JSON (final for import)
│       ├── fuinjutsu_updated.json
│       ├── taijutsu_updated.json
│       └── ...
│
└── docs/                               # NEW: Documentation
    ├── CLAUDE.md                       # Move from root
    └── techniques_types_and_subtypes.md
```

## Detailed Changes

### 1. Service Layer (`techniques/services/`)

**Purpose**: Encapsulate business logic for parsing and processing technique data

**Key Files**:

- **`parsers.py`**: Base classes and shared parsing utilities
  ```python
  class BaseTechniqueParser:
      """Abstract base class for technique parsers"""
      def parse_from_markdown(self, md_file_path: str) -> Dict[str, Dict]
      def convert_to_json(self, techniques: Dict) -> List[Dict]
      def extract_stats(self, text: str) -> Dict
      def extract_description(self, lines: List[str]) -> str
  ```

- **Individual parsers** (`fuinjutsu_parser.py`, etc.): Type-specific parsing logic
  - Each inherits from `BaseTechniqueParser`
  - Implements type-specific field extraction
  - Handles special sections (Seal Slots, Defensive Maneuver, etc.)

- **`pdf_extractor.py`**: PDF extraction logic using docling
  - Move from `extract_techniques_docling.py`
  - Encapsulate docling DocumentConverter usage
  - Support configurable page ranges
  - Use as service, not standalone script

**Benefits**:
- Reusable code across management commands
- Testable in isolation
- Could be used by views/APIs in future
- Follows Django best practices (fat models, thin views, services for business logic)

### 2. Management Commands (`techniques/management/commands/`)

**New/Updated Commands**:

1. **`load_techniques.py`** ✓ (already exists, keep as-is)
   ```bash
   python manage.py load_techniques fuinjutsu_updated.json
   python manage.py load_techniques --all
   ```

2. **`extract_pdf.py`** (NEW - replaces standalone extract_techniques_docling.py)
   ```bash
   python manage.py extract_pdf data_sources/pdf/NarutoD20_redux.pdf --pages 104-105
   python manage.py extract_pdf data_sources/pdf/NarutoD20_redux.pdf --type fuinjutsu
   ```
   - Uses `services/pdf_extractor.py` (wraps docling DocumentConverter)
   - Outputs to `data_sources/extracted/`
   - Supports page ranges and technique type extraction

3. **`update_techniques.py`** (NEW - unified command)
   ```bash
   python manage.py update_techniques --type fuinjutsu
   python manage.py update_techniques --type all
   ```
   - Dynamically imports appropriate parser from services
   - Reads from `data_sources/extracted/`
   - Outputs to `data_sources/json/`
   - Optionally auto-loads into DB with `--load` flag

**Why Management Commands?**
- Integrated with Django ORM and settings
- Can be scheduled with cron/celery
- Access to Django's logging and error handling
- Can be called programmatically
- Discoverable via `python manage.py help`

### 3. Data Directory Restructure

**Rename `data/` → `data_sources/`**

**Rationale**:
- **Not `static/`**: That's for CSS/JS/images served by Django/Nginx
- **Not `media/`**: That's for user-uploaded files (MEDIA_ROOT)
- **Not `fixtures/`**: Too specific to Django's test fixtures
- **`data_sources/`** clearly indicates: "external data sources for processing"

**Structure**:
```
data_sources/
├── pdf/           # Source files (PDFs, etc.)
├── extracted/     # Intermediate processing output (markdown)
└── json/          # Final processed data ready for DB import
```

**Alternative Names Considered**:
- `pipeline_data/` - too generic
- `source_data/` - confusing with "source code"
- `imports/` - doesn't convey the multi-stage pipeline
- `data_sources/` - ✓ Clear, professional, descriptive

### 4. File Migrations

**From root to Django app**:
- `update_*.py` → Logic to `techniques/services/*_parser.py`
- `extract_techniques_docling.py` → Logic to `techniques/services/pdf_extractor.py`
- `extract_techniques.py` → Archive/delete (not in use)

**Documentation**:
- `CLAUDE.md` → `docs/CLAUDE.md` (keep symlink/copy in root if needed)
- `techniques_types_and_subtypes.md` → `docs/`

**Data files**:
- `techniques_clean.json` → `data_sources/json/` (or delete if redundant)
- `techniques_clean copy.json` → Delete (duplicate)
- `narutod20_techniques.db` → Archive or delete (old SQLite DB from extract_techniques.py)
- `NarutoD20_redux.pdf` → `data_sources/pdf/` (if exists in root)

## Implementation Steps

### Phase 1: Create New Structure (No Breaking Changes)
1. Create `techniques/services/` directory
2. Create `data_sources/` directory with subdirs
3. Create `docs/` directory

### Phase 2: Move Service Logic
4. Create `techniques/services/parsers.py` with base classes
5. Migrate each `update_*.py` script to a service class:
   - Extract parsing logic
   - Remove `if __name__ == '__main__'` blocks
   - Make reusable as classes/functions
6. Create `techniques/services/pdf_extractor.py` (using docling logic from extract_techniques_docling.py)

### Phase 3: Create Management Commands
7. Create `techniques/management/commands/extract_pdf.py`
8. Create `techniques/management/commands/update_techniques.py`
   - Implement dynamic parser loading
   - Add `--type` and `--load` flags

### Phase 4: Migrate Data Files
9. Move files from `data/` to `data_sources/`
10. Update all path references in code
11. Update CLAUDE.md with new paths

### Phase 5: Cleanup
12. Test all commands work
13. Delete old `update_*.py` files from root (6 files)
14. Delete old `extract_techniques_docling.py` from root
15. Archive/delete `extract_techniques.py` from root (unused)
16. Delete empty `data/` directory
17. Update `.gitignore` if needed

### Phase 6: Documentation
17. Update `CLAUDE.md` with new structure
18. Add docstrings to all service classes
19. Create migration guide for contributors

## Django Best Practices Alignment

✅ **Service Layer**: Business logic separated from views/models/commands
✅ **Management Commands**: Django-integrated scripts, not standalone
✅ **App-Centric**: All technique-related code in `techniques/` app
✅ **Clear Separation**: Models (data) → Services (logic) → Commands (interface)
✅ **Testable**: Services can be unit tested easily
✅ **Discoverable**: `python manage.py help` shows all commands
✅ **Reusable**: Services can be used by commands, views, APIs, celery tasks

## Benefits

1. **Professional Structure**: Follows Django conventions
2. **Maintainability**: Clear separation of concerns
3. **Testability**: Service layer can be tested independently
4. **Scalability**: Easy to add new technique types
5. **DRY**: Shared parsing logic in base classes
6. **Discoverability**: All technique operations in one app
7. **Type Safety**: Can add type hints to service layer
8. **Future-Proof**: Easy to add API endpoints using same services

## Example Usage After Reorganization

```bash
# Extract from PDF
python manage.py extract_pdf data_sources/pdf/narutod20_redux.pdf

# Update specific technique type
python manage.py update_techniques --type fuinjutsu

# Update all types
python manage.py update_techniques --type all

# Update and auto-load into database
python manage.py update_techniques --type fuinjutsu --load

# Load from JSON (existing command)
python manage.py load_techniques --all
```

## Programmatic Usage

```python
# In views, APIs, or other Django code
from techniques.services.fuinjutsu_parser import FuinjutsuParser

parser = FuinjutsuParser()
techniques = parser.parse_from_markdown('data_sources/extracted/fuinjutsu.md')
json_data = parser.convert_to_json(techniques)
```

## Notes

- Keep backward compatibility during migration
- Add deprecation warnings to old scripts before deleting
- Consider adding `pytest` for service layer testing
- Could add Celery tasks for async processing later
- Service layer makes it easy to add API endpoints (DRF) later
