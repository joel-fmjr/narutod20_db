"""
Genjutsu technique parser service.
"""

from .taijutsu_parser import TaijutsuParser


class GenjutsuParser(TaijutsuParser):
    """Parser for Genjutsu techniques (uses Taijutsu parser logic)."""

    def __init__(self):
        # Override technique_type
        self.technique_type = 'Genjutsu'
