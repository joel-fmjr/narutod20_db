"""
Community Compendium technique parser service.
"""

import re
from typing import Dict

from apps.core.services import BaseTechniqueParser


class CommunityCompendiumParser(BaseTechniqueParser):
    """Parser for Community Compendium techniques."""

    PAGE_MARKER_RE = re.compile(r'^<!--\s*page:\s*(\d+)\s*-->$')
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

    def parse_from_markdown(self, md_file_path: str) -> Dict[str, Dict]:
        """
        Parse community compendium techniques from chapter-style markdown.

        Each technique is assigned the most recent ``<!-- page: N -->`` marker.
        Technique types are discovered dynamically from the technique block.
        """
        techniques = {}

        with open(md_file_path, 'r', encoding='utf-8') as f:
            lines = [line.rstrip() for line in f]

        current_page = None
        current_block = []
        current_block_page = None

        for line in lines:
            marker = self.PAGE_MARKER_RE.match(line.strip())
            if marker:
                current_page = int(marker.group(1))
                continue

            if line.startswith('## '):
                if current_block:
                    self._parse_block(
                        current_block, current_block_page, techniques
                    )
                current_block = [line[3:].strip()]
                current_block_page = current_page
                continue

            if current_block:
                current_block.append(line)

        if current_block:
            self._parse_block(current_block, current_block_page, techniques)

        print(
            'Parsed '
            f'{len(techniques)} community compendium techniques from markdown'
        )
        return techniques

    def _parse_block(
        self, lines: list[str], page: int | None, techniques: Dict[str, Dict]
    ):
        """Parse one technique block."""
        if not lines or not lines[0].strip():
            return

        full_name, japanese_name, english_name = self.parse_technique_name(
            lines[0]
        )
        technique_data = {
            'name': full_name,
            'japanese_name': japanese_name,
            'english_name': english_name,
            'page': page,
        }

        type_line = ''
        type_line_idx = -1

        for idx, line in enumerate(lines[1:], 1):
            stripped_line = line.strip()
            if stripped_line and self._is_type_line(stripped_line):
                type_line = stripped_line
                type_line_idx = idx
                break

        if not type_line:
            page_label = page if page is not None else 'unknown'
            raise ValueError(
                'Unsupported or missing technique type for '
                f'"{full_name}" on page {page_label}.'
            )

        # Split merged "TypeLine Rank: ..." into separate lines so that
        # _parse_type_line doesn't consume stats as subtype and extract_stats
        # can find the Rank: token.
        rank_pos = re.search(r'\s+Rank[: ]', type_line)
        if rank_pos:
            stats_inline = type_line[rank_pos.start():].strip()
            type_line = type_line[: rank_pos.start()]
            lines = list(lines)
            lines.insert(type_line_idx + 1, stats_inline)

        self._parse_type_line(type_line, technique_data)
        technique_data['descriptors'] = self.extract_descriptors(type_line)

        stats_text, stats_start_idx = self.extract_stats(lines)
        if stats_text:
            technique_data.update(self.parse_stats(stats_text))

        description = self.extract_description(
            lines, type_line_idx, stats_start_idx
        )
        if description:
            technique_data['description'] = description

        self._extract_special_sections(lines, technique_data)
        techniques[full_name.upper()] = technique_data

    def _is_type_line(self, line: str) -> bool:
        """Return True when the line starts with a supported technique type."""
        normalized = re.sub(r'  +', ' ', line)
        return any(normalized.startswith(prefix) for prefix in self.TYPE_PREFIXES)

    def _parse_type_line(self, type_line: str, technique_data: Dict):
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

        # First group: subtype (may contain semicolon-separated requires)
        first = groups[0].strip()
        parts = re.split(r'[;,](?=\s*Requires)', first)
        parts = [p.strip() for p in parts]

        if parts[0].startswith('Requires'):
            technique_data['subtype'] = ''
            technique_data['requires'] = parts[0].replace('Requires', '').strip()
        else:
            technique_data['subtype'] = parts[0]
            for part in parts[1:]:
                if part.startswith('Requires'):
                    technique_data['requires'] = part.replace('Requires', '').strip()

        # Additional groups are always requirements (explicit or implicit)
        for group in groups[1:]:
            group = group.strip()
            req = group.removeprefix('Requires').strip()
            existing = technique_data.get('requires', '')
            technique_data['requires'] = f'{existing}; {req}'.strip('; ') if existing else req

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

    def _create_technique_dict(self, md_data: Dict) -> Dict:
        """Create JSON-ready technique data with dynamic type and page."""
        technique = super()._create_technique_dict(md_data)
        technique['type'] = md_data.get('type', technique['type'])
        technique['page'] = md_data.get('page')
        return technique
