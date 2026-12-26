"""Redux entries with dynamic types and standalone references."""

import re

from .parser import TechniqueParser


class HijutsuKinjutsuParser(TechniqueParser):
    def __init__(self, label: str = 'Hijutsu/Kinjutsu'):
        super().__init__(label)

    def _read_type(self, lines: list[str], data: dict) -> int:
        for index, line in enumerate(lines[1:], 1):
            line = line.strip()
            if not line:
                continue
            if line.startswith('See '):
                data.update(
                    description=line, type='', subtype='', descriptors=[]
                )
                return index

            cleaned = re.sub(r'\s*\[.*?\]\s*$', '', line)
            if match := re.match(r'^([^(]+)', cleaned):
                data['type'] = match[1].strip()
            if match := re.search(r'\((.*)\)', cleaned):
                self._parse_subtype(match[1], data)
            data['descriptors'] = self.extract_descriptors(line)
            return index
        return -1
