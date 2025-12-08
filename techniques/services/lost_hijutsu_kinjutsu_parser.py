"""
Lost Hijutsu and Kinjutsu technique parser service.
"""

from .hijutsu_kinjutsu_parser import HijutsuKinjutsuParser


class LostHijutsuKinjutsuParser(HijutsuKinjutsuParser):
    """Parser for Lost Hijutsu and Kinjutsu techniques."""

    def __init__(self):
        super().__init__()
        self.technique_type = 'Lost Hijutsu/Kinjutsu'
