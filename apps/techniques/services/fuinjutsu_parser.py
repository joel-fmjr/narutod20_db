"""
Fuinjutsu technique parser service.
"""

from apps.core.services import BaseTechniqueParser


class FuinjutsuParser(BaseTechniqueParser):
    """Parser for Fuinjutsu techniques."""

    def __init__(self):
        super().__init__('Fuinjutsu')
