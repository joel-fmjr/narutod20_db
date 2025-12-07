"""
Chakra Control technique parser service.
"""

from .taijutsu_parser import TaijutsuParser


class ChakraControlParser(TaijutsuParser):
    """Parser for Chakra Control techniques (uses Taijutsu parser logic)."""

    def __init__(self):
        # Override technique_type
        self.technique_type = 'Chakra Control'
