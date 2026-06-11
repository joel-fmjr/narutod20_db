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
        type_line_cleaned = re.sub(r'\s*\[.*?\]\s*$', '', type_line)
        type_pattern = '|'.join(
            re.escape(prefix) for prefix in self.TYPE_PREFIXES
        )

        type_match = re.match(rf'^({type_pattern})\b', type_line_cleaned)
        if type_match:
            technique_data['type'] = type_match.group(1).strip()

        subtype_match = re.search(r'\((.*)\)', type_line_cleaned)
        if subtype_match:
            subtype_full = subtype_match.group(1).strip()
            parts = re.split(r'[;:](?=\s*Requires)', subtype_full)
            parts = [part.strip() for part in parts]

            if parts[0].startswith('Requires'):
                technique_data['subtype'] = ''
                technique_data['requires'] = (
                    parts[0].replace('Requires', '').strip()
                )
            else:
                technique_data['subtype'] = parts[0]

                for part in parts[1:]:
                    if part.startswith('Requires'):
                        technique_data['requires'] = part.replace(
                            'Requires', ''
                        ).strip()

    def _create_technique_dict(self, md_data: Dict) -> Dict:
        """Create JSON-ready technique data with dynamic type and page."""
        technique = super()._create_technique_dict(md_data)
        technique['type'] = md_data.get('type', technique['type'])
        technique['page'] = md_data.get('page')
        return technique
