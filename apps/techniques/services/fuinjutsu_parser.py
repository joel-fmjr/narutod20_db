"""
Fuinjutsu technique parser service.
"""

import re
from typing import Dict

from apps.core.services.parsers import BaseTechniqueParser


class FuinjutsuParser(BaseTechniqueParser):
    """Parser for Fuinjutsu techniques."""

    def __init__(self):
        super().__init__('Fuinjutsu')

    def parse_from_markdown(self, md_file_path: str) -> Dict[str, Dict]:
        """
        Parse Fuinjutsu techniques from markdown file.

        Args:
            md_file_path: Path to markdown file

        Returns:
            Dictionary with technique names (uppercase) as keys
        """
        techniques = {}

        with open(md_file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Split by technique headers (## TECHNIQUE NAME)
        technique_blocks = re.split(r'\n## ', content)

        for idx, block in enumerate(technique_blocks):
            # For first block, remove leading "## " if present
            if idx == 0 and block.startswith('## '):
                block = block[3:]
            elif idx == 0:
                # First block before any ## headers, skip it
                continue

            lines = [line.rstrip() for line in block.split('\n')]
            if not lines or not lines[0].strip():
                continue

            # Parse technique name to extract Japanese and English names
            full_name, japanese_name, english_name = self.parse_technique_name(
                lines[0]
            )

            # Initialize technique data
            technique_data = {
                'name': full_name,
                'japanese_name': japanese_name,
                'english_name': english_name,
            }

            # Find the type line (contains "Fuinjutsu")
            type_line = ''
            type_line_idx = -1
            for i, line in enumerate(lines[1:], 1):
                if 'Fuinjutsu' in line:
                    type_line = line.strip()
                    type_line_idx = i
                    break

            if type_line:
                # Parse subtype and requires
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
                'Seal Slots:',
            ]

            # Mastery
            mastery = self.extract_special_section(
                lines, 'Mastery -', stop_sections
            )
            if mastery:
                technique_data['mastery'] = mastery

            # Empower
            empower = self.extract_special_section(
                lines, 'Empower -', stop_sections
            )
            if empower:
                technique_data['empower'] = empower

            # Defensive Maneuver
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

            # Expendable Component
            for i, line in enumerate(lines):
                if line.strip().startswith(
                    'Expendable Component'
                ) or line.strip().startswith('Expendable Components -'):
                    comp_text = line.strip()
                    if ' - ' in comp_text:
                        comp_text = comp_text.split(' - ', 1)[1]
                    elif '–' in comp_text:
                        comp_text = comp_text.split('–', 1)[1].strip()
                    technique_data['expendable_component'] = comp_text.strip()
                    break

            # Scribe
            for line in lines:
                if line.strip().startswith('Scribe -'):
                    technique_data['scribe'] = line.strip()[
                        len('Scribe -') :
                    ].strip()
                    break

            # XP Cost
            for line in lines:
                if line.strip().startswith('XP Cost -'):
                    technique_data['xp_cost'] = line.strip()[
                        len('XP Cost -') :
                    ].strip()
                    break

            # Seal Slots
            for line in lines:
                if line.strip().startswith('Seal Slots:'):
                    seal_slots_text = line.strip()[
                        len('Seal Slots:') :
                    ].strip()
                    seal_match = re.search(r'(\d+|Varies)', seal_slots_text)
                    if seal_match:
                        technique_data['seal_slots'] = seal_match.group(1)
                    break

            # Use uppercase name as key for matching
            techniques[full_name.upper()] = technique_data

        print(f'Parsed {len(techniques)} Fuinjutsu techniques from markdown')
        return techniques

    def _parse_type_line(self, type_line: str, technique_data: Dict):
        """
        Parse subtype and requires from type line.

        Args:
            type_line: Line containing technique type
            technique_data: Dictionary to update with parsed data
        """
        # Extract everything after "Fuinjutsu" until the end of line
        fuinjutsu_match = re.search(r'Fuinjutsu\s*(.*)$', type_line)
        if fuinjutsu_match:
            remainder = fuinjutsu_match.group(1).strip()

            # Parse the content within parentheses, handling nested parens
            if remainder.startswith('('):
                # Find the matching closing parenthesis
                paren_count = 0
                end_idx = 0
                for i, char in enumerate(remainder):
                    if char == '(':
                        paren_count += 1
                    elif char == ')':
                        paren_count -= 1
                        if paren_count == 0:
                            end_idx = i
                            break

                if end_idx > 0:
                    content = remainder[1:end_idx].strip()
                    # Split by semicolon or colon followed by "Requires"
                    parts = re.split(r'[;:](?=\s*Requires)', content)
                    parts = [p.strip() for p in parts]

                    # Check if the first part is "Requires"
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
