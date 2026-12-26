"""Canonical technique sources, including the public CLI names."""

from dataclasses import dataclass
from pathlib import Path

from apps.core.services import BaseTechniqueParser

from .chakra_control_parser import ChakraControlParser
from .community_compendium_parser import CommunityCompendiumParser
from .fuinjutsu_parser import FuinjutsuParser
from .genjutsu_parser import GenjutsuParser
from .hijutsu_kinjutsu_parser import HijutsuKinjutsuParser
from .lost_hijutsu_kinjutsu_parser import LostHijutsuKinjutsuParser
from .ninjutsu_parser import NinjutsuParser
from .taijutsu_parser import TaijutsuParser
from .training_parser import TrainingParser

JSON_DIR = Path('data_sources/json/techniques')
MARKDOWN_DIR = Path('data_sources/extracted/techniques')


@dataclass(frozen=True)
class TechniqueSource:
    key: str
    parser: type[BaseTechniqueParser]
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
    TechniqueSource('chakra_control', ChakraControlParser, (113, 119)),
    TechniqueSource('fuinjutsu', FuinjutsuParser, (121, 127)),
    TechniqueSource('genjutsu', GenjutsuParser, (129, 141)),
    TechniqueSource('ninjutsu', NinjutsuParser, (149, 207)),
    TechniqueSource('taijutsu', TaijutsuParser, (211, 232)),
    TechniqueSource('training', TrainingParser, (234, 237)),
    TechniqueSource(
        'special_styles_and_schools', HijutsuKinjutsuParser, (239, 250)
    ),
    TechniqueSource('hijutsu_kinjutsu', HijutsuKinjutsuParser, (258, 265)),
    TechniqueSource(
        'lost_hijutsu_kinjutsu', LostHijutsuKinjutsuParser, (265, 277)
    ),
    TechniqueSource(
        'people_org_hijutsu_kinjutsu',
        HijutsuKinjutsuParser,
        (277, 307),
        stem='clan_org_hijutsu_kinjutsu',
    ),
    TechniqueSource('clone_techniques', NinjutsuParser, (307, 310)),
    TechniqueSource('clan_techniques', HijutsuKinjutsuParser, (313, 352)),
    TechniqueSource(
        'community_compendium',
        CommunityCompendiumParser,
        None,
        book='community-compendium',
        markdown_file='community_compendium/chapter-08-techniques.md',
    ),
)
