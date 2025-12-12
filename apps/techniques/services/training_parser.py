"""
Training technique parser service.
"""

from .taijutsu_parser import TaijutsuParser


class TrainingParser(TaijutsuParser):
    """Parser for Training techniques (uses Taijutsu parser logic)."""

    def __init__(self):
        # Override technique_type
        self.technique_type = 'Training'
