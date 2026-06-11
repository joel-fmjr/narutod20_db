# Technique Source Books Design

Date: 2026-06-11
Status: Approved in conversation, pending final spec review

## Objective

Add explicit source-book support to techniques, preserve page metadata per book, and import techniques from the Community Compendium 2022 alongside the existing Naruto d20 Redux v1.3 data.

The system must:

- store the source book for every technique in a controlled database catalog;
- allow the same technique name to exist more than once when it comes from different books;
- expose `source_book` in technique list, detail, and filter metadata responses;
- support filtering by source book;
- keep Redux techniques available;
- add Community Compendium techniques from versioned source files in this repository;
- return techniques from both books by default when no source filter is provided.

## Scope

This design covers:

- Django data model changes for technique identity and source-book cataloging;
- source-data versioning strategy inside this repository;
- import pipeline changes for Redux and Community Compendium technique data;
- API and filter contract changes;
- migration and regression-test strategy.

This design does not cover:

- frontend implementation details outside the existing API contract;
- ingestion of additional books beyond the two books defined here;
- generic source-book support for feats or other domains.

## Current Constraints

- `Technique.name` is globally unique today.
- `load_techniques` identifies a technique only by `name`.
- `Technique.page` already exists and is exposed in the API.
- Redux page backfill currently depends on markdown stored in the sibling `naruto-rag` repository.
- The new Community Compendium markdown is similar to current technique markdown, but it comes from a different source and must be versioned in this repository.

Those constraints mean source-book support is not just a filter addition. The identity of a technique record must change.

## Decisions

### 1. Source books are a database catalog

Create a new `SourceBook` model and link `Technique` to it with `ForeignKey`.

`SourceBook` fields:

- `slug`: unique, stable API-facing identifier;
- `name`: unique display name.

No additional metadata is required now. The user stated that the set of books is stable and no new releases are expected in the near term, so a minimal catalog is enough.

Initial rows:

- `naruto-d20-redux-v1-3` / `Naruto d20 Redux v1.3`
- `community-compendium-2022` / `Community Compendium 2022`

### 2. Technique identity becomes book-aware

`Technique.name` must no longer be globally unique.

Replace the current uniqueness rule with a composite uniqueness constraint on:

- `name`
- `source_book`

This allows the same named technique to exist in both books while still preventing duplicates inside the same book.

### 3. Page remains on Technique

`page` continues to live on `Technique`, not on `SourceBook`.

Reason:

- page numbers belong to a specific technique occurrence inside a specific book;
- the same technique name can exist in multiple books with different pages;
- page is part of the per-source record, not shared catalog metadata.

### 4. Community Compendium source is versioned here

The Community Compendium markdown must be copied into this repository and treated as a first-class source input.

The import flow must not depend on the sibling `naruto-rag` repository for Community Compendium data.

Redux may continue using its current source flow initially, but the new work must not require the external repository for the Compendium path.

### 5. API defaults include both books

If `source_book` is not provided, the API returns techniques from both books.

The API must expose `source_book` in:

- technique list responses;
- technique detail responses;
- `filter_options`.

## Proposed Data Model

### SourceBook

Create a new model:

- `slug: CharField(unique=True)`
- `name: CharField(unique=True)`

Default ordering should be by `name`.

### Technique

Add:

- `source_book = ForeignKey(SourceBook, on_delete=PROTECT, related_name="techniques")`

Change constraints:

- remove `unique=True` from `name`;
- add `UniqueConstraint(fields=["name", "source_book"], name="uniq_technique_name_source_book")`.

The `PROTECT` delete behavior is intentional. Techniques should never lose their source book because a catalog row was deleted.

## Source Data Layout

Store the new book input under versioned project data directories rather than relying on an external checkout.

Concrete layout:

- Redux source files remain under the existing `data_sources/...` structure;
- Community Compendium source markdown is versioned at `data_sources/extracted/techniques/community_compendium/chapter-08-techniques.md`;
- generated JSON for Compendium techniques is versioned at `data_sources/json/techniques/community_compendium.json`.

This keeps the new source local to the repository and avoids inventing a second storage convention just for one book.

## Import and Parsing Design

### Loader behavior

`load_techniques` must stop treating `name` as the entire identity.

New lookup behavior:

- resolve the `SourceBook` row for the incoming data;
- `update_or_create` using `name` plus `source_book`;
- keep all other fields in `defaults`.

This ensures:

- Redux updates only affect Redux rows;
- Compendium updates only affect Compendium rows;
- same-name techniques from different books remain separate.

### JSON payload requirements

Every imported technique dataset must carry source-book identity explicitly via command-level mapping from input file to source book.

Chosen approach:

- Redux JSON files map to the Redux `SourceBook`;
- `community_compendium.json` maps to the Community Compendium `SourceBook`;
- the loader resolves the target `SourceBook` before processing records from the file.

The critical requirement is that the loader must not guess the source book from the technique name.

### Community Compendium parsing

The Compendium markdown is similar to current technique markdown, so the parser strategy should prioritize reuse.

Recommended parser structure:

- reuse existing parser classes for shared extraction logic where possible;
- isolate Compendium-specific formatting differences in a dedicated parser or thin normalization layer;
- avoid forking the entire parser stack unless the Compendium format proves materially different.

If the Compendium is supplied as one large markdown chapter, the update command should support that input directly instead of requiring manual pre-splitting into multiple files before parsing.

### Page extraction

Compendium technique pages should be captured from markdown page markers such as:

- `<!-- page: 126 -->`

The page-aware import path should assign the current page marker to each subsequent technique until the next marker is encountered.

Redux pages already exist and must be preserved.

## API Contract

### Serializers

Expose `source_book` in both list and detail serializers.

Chosen representation:

```json
{
  "source_book": {
    "slug": "community-compendium-2022",
    "name": "Community Compendium 2022"
  }
}
```

A nested object is preferable to a bare string because it gives clients a stable identifier and a display label without additional lookups.

### Filters

Add source-book filters following existing project patterns:

- `source_book`
- `source_book__in`

These filters should operate on the source-book slug and be case-insensitive.

### Filter options

Extend `filter_options` with available source books.

Recommended structure:

- `all_source_books`: array of objects with `slug` and `name`

This is more durable than returning only labels because clients can render by `name` and filter by `slug`.

### Default listing behavior

No implicit book restriction should be applied. The list endpoint should return records from both books unless the caller filters by source.

## Migration Strategy

### Schema migration

Create migrations to:

- create `SourceBook`;
- add nullable `Technique.source_book` temporarily;
- remove global uniqueness from `Technique.name`;
- add composite uniqueness on `name + source_book`.

### Data migration

Create a data migration to:

- insert the two initial source books;
- assign all existing techniques to `Naruto d20 Redux v1.3`.

After existing rows are populated, make `Technique.source_book` non-nullable.

This sequence avoids breaking current production data while moving to the new identity model.

## Error Handling

The import commands should fail clearly when:

- a referenced source book cannot be resolved;
- a Compendium source file is missing;
- parsed records would violate the `name + source_book` uniqueness rule unexpectedly.

The commands should report enough context to identify:

- the source book being loaded;
- the input file being processed;
- the technique name that failed.

## Testing Strategy

Add regression coverage for the new identity and filter behavior.

### Model tests

- techniques with the same `name` but different `source_book` are valid;
- duplicate `name + source_book` is rejected;
- `source_book` is required after migrations complete.

### Loader tests

- loader creates separate rows for identical names from different books;
- loader updates the correct row when the same book is loaded again;
- loader preserves Redux rows when loading Compendium data.

### API tests

- list serializer exposes `source_book`;
- detail serializer exposes `source_book`;
- unfiltered list returns techniques from both books;
- `source_book` filter works;
- `source_book__in` filter works;
- `filter_options` returns `all_source_books`.

### Parsing and page tests

- Compendium parsing associates techniques with the Compendium book;
- page markers are read correctly from Compendium markdown;
- Redux page values remain intact after migration and reload.

## Implementation Notes

To keep the work bounded:

- do not introduce a generic multi-book framework for every domain;
- do not redesign the entire parser architecture unless Compendium parsing forces it;
- keep the catalog minimal;
- use book slug as the stable filter identifier.

## Recommended Rollout Order

1. Add `SourceBook` and migrate existing Redux techniques.
2. Extend serializers, filters, and `filter_options`.
3. Update the loader to use `name + source_book`.
4. Version Compendium markdown and generated JSON in this repository.
5. Add the Compendium parsing/import path.
6. Add regression tests for identity, filtering, and page capture.

## Success Criteria

The feature is complete when:

- every technique row is associated with a source book;
- Redux and Compendium can both contain a technique with the same name;
- `source_book` is exposed in list, detail, and filter metadata responses;
- the API can filter by source book;
- Compendium techniques are imported from versioned project files;
- unfiltered API results include both books;
- page metadata is preserved per book.
