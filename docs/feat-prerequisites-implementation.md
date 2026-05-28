# Feat Prerequisites Implementation

## Summary

Feat prerequisites now keep the original source text and also expose a structured representation for querying and API consumers.

The original `Feat.prerequisite` field remains the canonical imported text. Structured data is derived from that text during `load_feats`, so existing source JSON and API consumers can continue using the text field while newer consumers can read normalized feat links and typed non-feat requirements.

## Data Model

`Feat.prerequisite_feats` is a self-referential many-to-many relation through `FeatPrerequisite`.

`FeatPrerequisite` stores:

- `feat`: the feat being unlocked or selected.
- `required_feat`: another feat that is required.
- `raw_text`: the source prerequisite clause.
- `order`: the original clause order.

`FeatRequirement` stores non-feat prerequisites:

- `feat`: the owning feat.
- `type`: normalized requirement type, such as `skill_rank`, `ability_score`, `base_attack_bonus`, `chakra_pool`, `class_ability`, `class_level`, `character_level`, `bloodline`, `technique`, `feat_group`, or `free_text`.
- `name`: normalized requirement label.
- `value`: numeric threshold when available.
- `raw_text`: the source prerequisite clause.
- `order`: the original clause order.

## Sync Behavior

`apps.feats.services.prerequisites.sync_feat_prerequisites()` rebuilds structured prerequisite rows from `Feat.prerequisite`.

The sync process:

- Splits prerequisite text by commas while preserving commas inside parentheses.
- Resolves exact case-insensitive matches against existing feat names into `FeatPrerequisite`.
- Parses common non-feat requirements into typed `FeatRequirement` rows.
- Falls back to `free_text` when a clause cannot be safely normalized.
- Deletes and recreates structured rows for a feat each time it syncs.

`load_feats` calls this sync after loading feat records, ensuring all feat names are available before resolving feat-to-feat prerequisites.

## API and Admin

`FeatSerializer` now includes:

- `prerequisite`: original text.
- `prerequisite_feats`: resolved feat requirements with `required_feat`, `raw_text`, and `order`.
- `requirements`: typed non-feat requirements.

`FeatViewSet` prefetches structured prerequisite relations and allows search through requirement names/raw text and required feat names.

The Django admin exposes inlines for both `FeatPrerequisite` and `FeatRequirement`.

## Operational Commands

Apply the schema migration:

```bash
python manage.py migrate
```

Regenerate feat JSON and load the database:

```bash
python manage.py update_feats --type all --load
```

Load existing feat JSON and resync structured prerequisites:

```bash
python manage.py load_feats --all
```

Inside the development Docker Compose stack:

```bash
docker-compose -f docker-compose.dev.yml exec web python manage.py migrate
docker-compose -f docker-compose.dev.yml exec web python manage.py update_feats --type all --load
```

## Validation

The implementation is covered by:

- API tests for serialized structured prerequisites.
- Parser/sync tests for feat links, ability scores, base attack bonus, skill ranks, feat groups, and idempotent rebuilds.
- Existing feats and techniques tests to catch integration regressions.
