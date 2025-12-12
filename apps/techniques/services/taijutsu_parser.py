"""
Taijutsu technique parser service.
"""

import re
from typing import Dict

from apps.core.services.parsers import BaseTechniqueParser


class TaijutsuParser(BaseTechniqueParser):
    """Parser for Taijutsu techniques."""

    def __init__(self):
        super().__init__('Taijutsu')

    def parse_from_markdown(self, md_file_path: str) -> Dict[str, Dict]:
        """
        Parse Taijutsu techniques from markdown file.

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

            # Parse technique name to extract Japanese and English names
            full_name, japanese_name, english_name = self.parse_technique_name(
                lines[0]
            )
            technique_data = {
                'name': full_name,
                'japanese_name': japanese_name,
                'english_name': english_name,
            }

            # Find type line
            type_line = ''
            type_line_idx = -1
            for i, line in enumerate(lines[1:], 1):
                if self.technique_type in line:
                    type_line = line.strip()
                    type_line_idx = i
                    break

            if type_line:
                # Parse subtype and requires (Taijutsu-specific logic)
                self._parse_type_line(type_line, technique_data)
                # Extract descriptors
                technique_data['descriptors'] = self.extract_descriptors(
                    type_line
                )

            # Extract stats
            stats_text, stats_start_idx = self.extract_stats(lines)
            if stats_text:
                stats = self.parse_stats(stats_text)
                technique_data.update(stats)

            # Extract description
            description = self.extract_description(
                lines, type_line_idx, stats_start_idx
            )
            if description:
                technique_data['description'] = description

            # Extract special sections
            stop_sections = [
                '##',
                'Material Focus -',
                'Empower -',
                'Mastery -',
                'Defensive Maneuver',
                'Expendable Component',
                'Scribe -',
                'XP Cost -',
            ]

            mastery = self.extract_special_section(
                lines, 'Mastery -', stop_sections
            )
            if mastery:
                technique_data['mastery'] = mastery

            empower = self.extract_special_section(
                lines, 'Empower -', stop_sections
            )
            if empower:
                technique_data['empower'] = empower

            defensive = self.extract_special_section(
                lines, 'Defensive Maneuver', stop_sections
            )
            if defensive:
                technique_data['defensive_maneuver'] = defensive

            # Material Focus
            for line in lines:
                if line.strip().startswith('Material Focus -'):
                    technique_data['material_focus'] = line.strip()[
                        len('Material Focus -') :
                    ].strip()
                    break

            # Use uppercase name as key
            techniques[full_name.upper()] = technique_data

        print(
            f'Parsed {len(techniques)} {self.technique_type} techniques from markdown'
        )
        return techniques

    def _parse_type_line(self, type_line: str, technique_data: Dict):
        """
        Parse subtype and requires from type line (Taijutsu-specific).

        Args:
            type_line: Line containing technique type
            technique_data: Dictionary to update with parsed data
        """
        # Remove trailing [...] tags
        type_line_cleaned = re.sub(r'\s*\[.*?\]\s*$', '', type_line)

        # Match from technique type with parentheses to the end
        subtype_pattern = rf'{re.escape(self.technique_type)}\s*\((.*)\)\s*$'
        subtype_match = re.search(subtype_pattern, type_line_cleaned)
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
