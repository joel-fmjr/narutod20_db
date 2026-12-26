"""Canonical feat sources, including the public CLI names."""

from dataclasses import dataclass
from pathlib import Path

JSON_DIR = Path('data_sources/json/feats')
MARKDOWN_DIR = Path('data_sources/extracted/feats')
REDUX = 'naruto-d20-redux-v1-3'
MODERN = 'd20-modern'
COMPENDIUM = 'community-compendium'

# Reviewed before pages were tracked. Every other book must state its pages.
BOOKS_WITHOUT_PAGES = frozenset({REDUX, MODERN})


@dataclass(frozen=True)
class FeatSource:
    key: str
    book: str = REDUX

    @property
    def markdown(self) -> Path:
        return MARKDOWN_DIR / f'{self.key}.md'

    @property
    def output(self) -> Path:
        return JSON_DIR / f'{self.key}.json'


SOURCES = (
    FeatSource('general_feats'),
    FeatSource('first_level_feats'),
    FeatSource('technique_feats'),
    FeatSource('weaponry_feats'),
    FeatSource('meta_chakra_feats'),
    FeatSource('class_based_feats'),
    FeatSource('item_creation_feats'),
    FeatSource('clan_feats'),
    FeatSource('d20_modern', book=MODERN),
    FeatSource('community_compendium', book=COMPENDIUM),
)
