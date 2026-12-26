"""Canonical technique sources, including the public CLI names."""

from dataclasses import dataclass
from pathlib import Path

from .community_compendium_parser import CommunityCompendiumParser
from .hijutsu_kinjutsu_parser import HijutsuKinjutsuParser
from .parser import TechniqueParser

JSON_DIR = Path('data_sources/json/techniques')
MARKDOWN_DIR = Path('data_sources/extracted/techniques')


@dataclass(frozen=True)
class TechniqueSource:
    key: str
    parser: TechniqueParser
    pages: tuple[int, int] | None
    book: str = 'naruto-d20-redux-v1-3'
    stem: str = ''
    markdown_file: str = ''

    @property
    def markdown(self) -> Path:
        return MARKDOWN_DIR / (
            self.markdown_file or f'{self.stem or self.key}.md'
        )

    @property
    def output(self) -> Path:
        return JSON_DIR / f'{self.stem or self.key}.json'


SOURCES = (
    TechniqueSource(
        'chakra_control', TechniqueParser('Chakra Control'), (113, 119)
    ),
    TechniqueSource('fuinjutsu', TechniqueParser('Fuinjutsu'), (121, 127)),
    TechniqueSource('genjutsu', TechniqueParser('Genjutsu'), (129, 141)),
    TechniqueSource('ninjutsu', TechniqueParser('Ninjutsu'), (149, 207)),
    TechniqueSource('taijutsu', TechniqueParser('Taijutsu'), (211, 232)),
    TechniqueSource('training', TechniqueParser('Training'), (234, 237)),
    TechniqueSource(
        'special_styles_and_schools', HijutsuKinjutsuParser(), (239, 250)
    ),
    TechniqueSource('hijutsu_kinjutsu', HijutsuKinjutsuParser(), (258, 265)),
    TechniqueSource(
        'lost_hijutsu_kinjutsu',
        HijutsuKinjutsuParser('Lost Hijutsu/Kinjutsu'),
        (265, 277),
    ),
    TechniqueSource(
        'people_org_hijutsu_kinjutsu',
        HijutsuKinjutsuParser(),
        (277, 307),
        stem='clan_org_hijutsu_kinjutsu',
    ),
    TechniqueSource(
        'clone_techniques', TechniqueParser('Ninjutsu'), (307, 310)
    ),
    TechniqueSource('clan_techniques', HijutsuKinjutsuParser(), (313, 352)),
    TechniqueSource('relic_techniques', HijutsuKinjutsuParser(), (424, 426)),
    TechniqueSource('epic_techniques', HijutsuKinjutsuParser(), (442, 447)),
    TechniqueSource(
        'community_compendium',
        CommunityCompendiumParser(),
        None,
        book='community-compendium',
        markdown_file='community_compendium/chapter-08-techniques.md',
    ),
    TechniqueSource(
        'community_compendium_other_chapters',
        CommunityCompendiumParser(),
        None,
        book='community-compendium',
        markdown_file=(
            'community_compendium/techniques-outside-chapter-08.md'
        ),
    ),
)
