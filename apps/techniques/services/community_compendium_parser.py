"""
Community Compendium technique parser service.
"""

import re

from .parser import TechniqueParser


class CommunityCompendiumParser(TechniqueParser):
    """Parser for Community Compendium techniques."""

    TYPE_PREFIXES = (
        'Chakra Control',
        'Fuinjutsu',
        'Genjutsu',
        'Ninjutsu',
        'Taijutsu',
        'Training',
    )

    def __init__(self):
        super().__init__('Community Compendium')

    @property
    def label(self) -> str:
        return 'community compendium'

    def _read_type(self, lines: list[str], data: dict) -> int:
        for index, line in enumerate(lines[1:], 1):
            line = line.strip()
            if not self._is_type_line(line):
                continue

            # The chapter sometimes prints the stats on the type line.
            if rank := re.search(r'\s+Rank[: ]', line):
                lines.insert(index + 1, line[rank.start() :].strip())
                line = line[: rank.start()]
            self._parse_type_line(line, data)
            data['descriptors'] = self.extract_descriptors(line)
            return index

        page = data['page'] if data['page'] is not None else 'unknown'
        raise ValueError(
            'Unsupported or missing technique type for '
            f'"{data["name"]}" on page {page}.'
        )

    def _is_type_line(self, line: str) -> bool:
        """Return True when the line starts with a supported technique type."""
        normalized = re.sub(r'  +', ' ', line)
        return any(
            normalized.startswith(prefix) for prefix in self.TYPE_PREFIXES
        )

    def _parse_type_line(self, type_line: str, technique_data: dict):
        """Parse dynamic type, subtype, and requires from the type line."""
        type_line = re.sub(r'  +', ' ', type_line)
        # Remove all [...] descriptor blocks before parsing groups
        type_line_cleaned = re.sub(r'\s*\[.*?\]\s*', ' ', type_line).strip()
        type_pattern = '|'.join(
            re.escape(prefix) for prefix in self.TYPE_PREFIXES
        )

        type_match = re.match(rf'^({type_pattern})\b', type_line_cleaned)
        if type_match:
            technique_data['type'] = type_match.group(1).strip()

        groups = self._extract_paren_groups(type_line_cleaned)
        if not groups:
            return

        self._parse_subtype(groups[0], technique_data, separators='[;,]')

        # Additional groups are always requirements (explicit or implicit)
        for group in groups[1:]:
            group = group.strip()
            req = group.removeprefix('Requires').strip()
            existing = technique_data.get('requires', '')
            technique_data['requires'] = (
                f'{existing}; {req}'.strip('; ') if existing else req
            )

    def _extract_paren_groups(self, text: str) -> list[str]:
        """Return contents of each top-level parenthetical group in text."""
        groups = []
        depth = 0
        start = -1
        for i, c in enumerate(text):
            if c == '(':
                depth += 1
                if depth == 1:
                    start = i + 1
            elif c == ')':
                depth -= 1
                if depth == 0 and start != -1:
                    groups.append(text[start:i])
                    start = -1
        return groups
