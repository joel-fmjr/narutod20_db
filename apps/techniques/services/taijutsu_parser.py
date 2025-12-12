"""
Taijutsu technique parser service.
"""

from apps.core.services import BaseTechniqueParser


class TaijutsuParser(BaseTechniqueParser):
    """Parser for Taijutsu techniques."""

    def __init__(self):
        super().__init__('Taijutsu')
