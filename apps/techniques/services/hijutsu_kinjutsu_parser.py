"""
Hijutsu and Kinjutsu technique parser service.
"""

import re
from typing import Dict

from apps.core.services import BaseTechniqueParser


class HijutsuKinjutsuParser(BaseTechniqueParser):
    """Parser for Hijutsu and Kinjutsu techniques."""

    def __init__(self):
        super().__init__('Hijutsu/Kinjutsu')

    def parse_from_markdown(self, md_file_path: str) -> Dict[str, Dict]:
        """
        Parse Hijutsu/Kinjutsu techniques from markdown file.

        Note: Unlike other parsers, Hijutsu/Kinjutsu techniques don't have a fixed type.
        The type is extracted dynamically from each technique's type line.

        Args:
            md_file_path: Path to markdown file

        Returns:
            Dictionary with technique names (uppercase) as keys
        """
        techniques = {}

        with open(md_file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Split by technique headers
        technique_blocks = re.split(r'\n## ', content)

        for idx, block in enumerate(technique_blocks):
            if idx == 0 and block.startswith('## '):
                block = block[3:]
            elif idx == 0:
                continue

            lines = [line.rstrip() for line in block.split('\n')]
            if not lines or not lines[0].strip():
                continue

            # Parse technique name
            full_name, japanese_name, english_name = self.parse_technique_name(
                lines[0]
            )
            technique_data = {
                'name': full_name,
                'japanese_name': japanese_name,
                'english_name': english_name,
            }

            # Find type line - first non-empty line after name
            type_line = ''
            type_line_idx = -1
            is_reference_technique = False

            for i, line in enumerate(lines[1:], 1):
                if line.strip():
                    type_line = line.strip()
                    type_line_idx = i

                    # Check if this is a reference technique
                    if type_line.startswith('See '):
                        is_reference_technique = True
                        technique_data['description'] = type_line
                        technique_data['type'] = ''
                        technique_data['subtype'] = ''
                        technique_data['descriptors'] = []
                    break

            if type_line and not is_reference_technique:
                # Parse type line (extracts dynamic type)
                self._parse_type_line(type_line, technique_data)
                technique_data['descriptors'] = self.extract_descriptors(
                    type_line
                )

            # Extract stats
            stats_text, stats_start_idx = self.extract_stats(lines)
            if stats_text:
                stats = self.parse_stats(stats_text)
                technique_data.update(stats)

            # Extract description (skip if reference technique)
            if not is_reference_technique:
                description = self.extract_description(
                    lines, type_line_idx, stats_start_idx
                )
                if description:
                    technique_data['description'] = description

            # Extract special sections using base method
            self._extract_special_sections(lines, technique_data)

            techniques[full_name.upper()] = technique_data

        print(
            f'Parsed {len(techniques)} {self.technique_type} techniques from markdown'
        )
        return techniques

    def _parse_type_line(self, type_line: str, technique_data: Dict):
        """
        Parse type, subtype and requires from type line.

        Unlike other parsers, this extracts the type dynamically since
        Hijutsu/Kinjutsu can be any type (Ninjutsu, Taijutsu, Fuinjutsu, etc.).

        Args:
            type_line: Line containing technique type
            technique_data: Dictionary to update with parsed data
        """
        # Remove trailing [...] tags
        type_line_cleaned = re.sub(r'\s*\[.*?\]\s*$', '', type_line)

        # Extract type (first word(s) before parenthesis)
        type_match = re.match(r'^([^(]+)', type_line_cleaned)
        if type_match:
            technique_type = type_match.group(1).strip()
            technique_data['type'] = technique_type

        # Match content in parentheses for subtype and requires
        subtype_match = re.search(r'\((.*)\)', type_line_cleaned)
        if subtype_match:
            subtype_full = subtype_match.group(1).strip()

            # Split by semicolon or colon followed by "Requires"
            parts = re.split(r'[;:](?=\s*Requires)', subtype_full)
            parts = [p.strip() for p in parts]

            # Check if first part is "Requires"
            if parts[0].startswith('Requires'):
                technique_data['subtype'] = ''
                technique_data['requires'] = (
                    parts[0].replace('Requires', '').strip()
                )
            else:
                # First part is the subtype
                technique_data['subtype'] = parts[0]

                # Extract requires clause if present
                for part in parts[1:]:
                    if part.startswith('Requires'):
                        technique_data['requires'] = part.replace(
                            'Requires', ''
                        ).strip()

    def _create_technique_dict(self, md_data: Dict) -> Dict:
        """
        Create technique dictionary from parsed markdown data.
        Overrides base method to use dynamic type from parsed data.

        Args:
            md_data: Parsed technique data

        Returns:
            Technique dictionary with all fields
        """
        # Get base dictionary
        technique = super()._create_technique_dict(md_data)

        # Override type if present in parsed data (dynamic type)
        if 'type' in md_data:
            technique['type'] = md_data['type']

        return technique
