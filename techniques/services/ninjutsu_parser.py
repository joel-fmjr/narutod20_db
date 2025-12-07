"""
Ninjutsu technique parser service.
"""

from .taijutsu_parser import TaijutsuParser


class NinjutsuParser(TaijutsuParser):
    """Parser for Ninjutsu techniques (uses Taijutsu parser logic)."""

    def __init__(self):
        # Override technique_type
        self.technique_type = 'Ninjutsu'
