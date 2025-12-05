# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Django web application for browsing and filtering Naruto D20 tabletop RPG techniques. The app displays 579 techniques extracted from the NarutoD20 Redux PDF with a single-page interface featuring real-time filtering, sorting, and AJAX-based detail views.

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

# Load technique data from JSON
.venv/bin/python manage.py load_techniques techniques_clean.json

# Access Django shell
.venv/bin/python manage.py shell
```

### Running the Application
```bash
# Start development server
.venv/bin/python manage.py runserver

# Access at http://localhost:8000
```

### Data Pipeline
The `extract_techniques.py` script extracts technique data from the NarutoD20 PDF and outputs to `techniques_clean.json`. This JSON file is then loaded into the Django database using the `load_techniques` management command.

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
1. **JSON Source** (`techniques_clean.json`): 579 techniques with 29 fields each
2. **Management Command** (`techniques/management/commands/load_techniques.py`): Loads JSON into Django ORM
3. **Model** (`techniques/models.py`): Technique model with indexed fields for filtering
4. **Views** (`techniques/views.py`):
   - `technique_list`: Renders main page with filtered/sorted/paginated techniques
   - `technique_detail`: JSON API endpoint for AJAX detail requests
5. **Template** (`techniques/templates/techniques/technique_list.html`): Single-page app with split-pane UI

### Frontend Interaction
The template uses vanilla JavaScript to fetch technique details via AJAX when a technique is clicked. Details are displayed in the right pane without page reload. The `loadTechnique(id)` function calls `/api/technique/<id>/` and populates the detail panel.

### Filtering and Ordering
View supports URL parameters:
- `?type=<type>` - Filter by technique type
- `?subtype=<subtype>` - Filter by subtype
- `?rank=<letter>` - Filter by rank letter
- `?search=<name>` - Search by technique name
- `?order_by=<field>` - Sort field (name, type, subtype, rank_number, rank_letter)
- `?direction=<asc|desc>` - Sort direction

## File Locations

### Key Files
- `techniques_clean.json`: Source data (579 techniques)
- `techniques/models.py`: Technique data model
- `techniques/views.py`: List and detail views
- `techniques/urls.py`: URL routing for the techniques app
- `techniques/management/commands/load_techniques.py`: Data import command
- `techniques/templates/techniques/technique_list.html`: Main UI template

### Django Configuration
- `naruto_techniques/settings.py`: Django settings
- `naruto_techniques/urls.py`: Root URL configuration
- `manage.py`: Django management script

## Database Schema

The SQLite database (`db.sqlite3`) contains a single `techniques` table with these indexed fields:
- `type` (technique_type in Python)
- `subtype`
- `rank_number`
- `rank_letter`

JSON fields store arrays (e.g., `tags`) using Django's JSONField.
