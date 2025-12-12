"""
Base parser classes and shared parsing utilities for technique data processing.
"""

import re
from abc import ABC, abstractmethod
from typing import Dict, List, Optional


class BaseTechniqueParser(ABC):
    """Abstract base class for technique parsers."""

    def __init__(self, technique_type: str):
        """
        Initialize parser with technique type.

        Args:
            technique_type: The type of technique (e.g., 'Fuinjutsu', 'Taijutsu')
        """
        self.technique_type = technique_type

    @abstractmethod
    def parse_from_markdown(self, md_file_path: str) -> Dict[str, Dict]:
        """
        Parse techniques from markdown file.

        Args:
            md_file_path: Path to markdown file

        Returns:
            Dictionary with technique names (uppercase) as keys
        """
        pass

    def convert_to_json(self, techniques: Dict[str, Dict]) -> List[Dict]:
        """
        Convert parsed techniques to JSON format.

        Args:
            techniques: Dictionary of parsed techniques

        Returns:
            List of technique dictionaries ready for JSON export
        """
        json_techniques = []

        for md_data in techniques.values():
            technique = self._create_technique_dict(md_data)
            json_techniques.append(technique)

        return json_techniques

    def _create_technique_dict(self, md_data: Dict) -> Dict:
        """
        Create technique dictionary from parsed markdown data.

        Args:
            md_data: Parsed technique data

        Returns:
            Technique dictionary with all fields
        """
        return {
            'name': md_data['name'],
            'japanese_name': md_data.get('japanese_name', ''),
            'english_name': md_data.get('english_name', ''),
            'type': self.technique_type,
            'subtype': md_data.get('subtype', ''),
            'descriptors': md_data.get('descriptors', []),
            'requires': md_data.get('requires', ''),
            'rank': md_data.get('rank', ''),
            'complexity': md_data.get('complexity', ''),
            'learn_dc': md_data.get('learn_dc', ''),
            'learn_successes': md_data.get('learn_successes', ''),
            'perform': md_data.get('perform', ''),
            'perform_dc': md_data.get('perform_dc', ''),
            'time': md_data.get('time', ''),
            'components': md_data.get('components', ''),
            'range': md_data.get('range', ''),
            'target': md_data.get('target', ''),
            'effect': md_data.get('effect', ''),
            'area': md_data.get('area', ''),
            'duration': md_data.get('duration', ''),
            'save': md_data.get('save', ''),
            'cr': md_data.get('cr', ''),
            'cost': md_data.get('cost', ''),
            'description': md_data.get('description', ''),
            'mastery': md_data.get('mastery', ''),
            'material_focus': md_data.get('material_focus', ''),
            'expendable_component': md_data.get('expendable_component', ''),
            'empower': md_data.get('empower', ''),
            'defensive_maneuver': md_data.get('defensive_maneuver', ''),
            'scribe': md_data.get('scribe', ''),
            'xp_cost': md_data.get('xp_cost', ''),
            'seal_slots': md_data.get('seal_slots', ''),
        }

    def extract_stats(self, lines: List[str]) -> tuple[str, int]:
        """
        Extract stats block from technique lines.

        Args:
            lines: Lines of technique text

        Returns:
            Tuple of (stats_text, stats_start_idx)
        """
        stats_text = ''
        stats_start_idx = -1

        for i, line in enumerate(lines):
            if line.strip().startswith('Rank:') or line.strip().startswith(
                'Rank '
            ):
                stats_start_idx = i
                stats_text = line.strip()

                # Continue collecting stats from next lines
                j = i + 1
                blank_line_count = 0
                while j < len(lines):
                    next_line = lines[j].strip()

                    # Stop at next technique header
                    if next_line.startswith('##'):
                        break

                    # Track blank lines but don't stop immediately
                    if not next_line:
                        blank_line_count += 1
                        # If we've seen more than 1 consecutive blank line, stop
                        if blank_line_count > 1:
                            break
                        j += 1
                        continue

                    # Reset blank line count when we see content
                    blank_line_count = 0

                    stat_keywords = [
                        'Range:',
                        'Target:',
                        'Duration:',
                        'Save:',
                        'Cost:',
                        'Time:',
                        'Components:',
                        'Perform:',
                        'Learn DC:',
                        'Area:',
                        'Effect:',
                        'CR:',
                    ]
                    if any(keyword in next_line for keyword in stat_keywords):
                        stats_text += ' ' + next_line
                        j += 1
                    else:
                        # Not a stat line and not blank - we've reached the description
                        break
                break

        return stats_text, stats_start_idx

    def parse_stats(self, stats_text: str) -> Dict:
        """
        Parse stats from stats text.

        Args:
            stats_text: Combined stats text

        Returns:
            Dictionary of parsed stats
        """
        stats = {}

        # Rank and complexity
        rank_match = re.search(r'Rank:?\s*(\d+)\s*\((\w+)\)', stats_text)
        if rank_match:
            stats['rank'] = int(rank_match.group(1))
            stats['complexity'] = rank_match.group(2)

        # Learn DC and successes
        learn_dc_match = re.search(r'Learn DC:?\s*(\d+)', stats_text)
        if learn_dc_match:
            stats['learn_dc'] = int(learn_dc_match.group(1))

        learn_succ_match = re.search(
            r'Learn DC:.*?(\d+)\s+s[eu]cc?ess(?:es)?', stats_text
        )
        if learn_succ_match:
            stats['learn_successes'] = int(learn_succ_match.group(1))

        # Perform
        perform_match = re.search(r'Perform:?\s*(\d+)', stats_text)
        if perform_match:
            stats['perform'] = int(perform_match.group(1))

        perform_dc_match = re.search(r'Perform:.*?\(DC\s*(\d+)\)', stats_text)
        if perform_dc_match:
            stats['perform_dc'] = int(perform_dc_match.group(1))

        # Other stats
        stat_patterns = {
            'time': r'Time:\s*([^;]+?)(?:;|$)',
            'components': r'Components:\s*([^;]+?)(?:;|$)',
            'range': r'Range:\s*([^;]+?)(?:;|$)',
            'target': r'Target:\s*([^;]+?)(?:;|$)',
            'effect': r'Effect:\s*([^;]+?)(?:;|$)',
            'duration': r'Duration:\s*([^;]+?)(?:;|$)',
            'save': r'Save:\s*([^;]+?)(?:;|$)',
            'area': r'Area:\s*([^;]+?)(?:;|$)',
            'cr': r'CR:\s*([^;]+?)(?:;|$)',
            'cost': r'Cost:\s*(\d+|\*)',
        }

        for key, pattern in stat_patterns.items():
            match = re.search(pattern, stats_text)
            if match:
                value = match.group(1).strip()
                if key == 'cost':
                    if value == '*':
                        stats[key] = value
                    else:
                        stats[key] = int(value)
                else:
                    stats[key] = value

        # Enhance range with detailed distance information
        if 'range' in stats:
            range_value = stats['range'].strip()
            range_details = {
                'Close': ' (10 ft. + 5 ft./2 levels)',
                'Medium': ' (20 ft. + 10 ft./2 levels)',
                'Long': ' (30 ft. + 15 ft./2 levels)',
            }

            for range_type, detail in range_details.items():
                # Check if range starts with the type (handles "Close *", etc.)
                if range_value.startswith(range_type):
                    # Insert detail before any trailing asterisks or other symbols
                    if range_value == range_type:
                        stats['range'] = range_value + detail
                    else:
                        # Extract the suffix (e.g., " *")
                        suffix = range_value[len(range_type) :]
                        stats['range'] = range_type + detail + suffix
                    break

        return stats

    def extract_description(
        self, lines: List[str], type_line_idx: int, stats_start_idx: int
    ) -> Optional[str]:
        """
        Extract description from technique lines, preserving markdown formatting.

        Args:
            lines: Lines of technique text
            type_line_idx: Index of type line
            stats_start_idx: Index of stats line

        Returns:
            Description text with markdown formatting or None
        """
        description_lines = []
        description_start_idx = (
            stats_start_idx + 1 if stats_start_idx >= 0 else type_line_idx + 1
        )

        if description_start_idx > 0:
            # Skip blank lines AND any remaining stat lines after stats_start_idx
            stat_keywords = [
                'Range:',
                'Target:',
                'Duration:',
                'Save:',
                'Cost:',
                'Time:',
                'Components:',
                'Perform:',
                'Learn DC:',
                'Area:',
                'Effect:',
                'CR:',
            ]

            while description_start_idx < len(lines):
                line = lines[description_start_idx].strip()
                # Skip blank lines or stat continuation lines
                if not line or any(
                    keyword in line for keyword in stat_keywords
                ):
                    description_start_idx += 1
                else:
                    break

            # Track consecutive blank lines to preserve paragraph breaks
            blank_line_count = 0

            for i in range(description_start_idx, len(lines)):
                line = lines[i]  # Keep original line with whitespace
                stripped_line = line.strip()
                # Normalize en-dashes for special section detection
                normalized_line = stripped_line.replace('–', '-')

                # Stop at special sections
                special_sections = [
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
                if any(
                    normalized_line.startswith(sec) for sec in special_sections
                ):
                    break

                # Stop at next technique header
                if normalized_line.startswith('##'):
                    break

                # Handle blank lines for paragraph separation
                if not stripped_line:
                    blank_line_count += 1
                    # Add blank line for paragraph break (but only one)
                    if blank_line_count == 1 and description_lines:
                        description_lines.append('')
                else:
                    blank_line_count = 0
                    # Preserve markdown formatting by keeping the stripped line
                    description_lines.append(stripped_line)

        if description_lines:
            # Join with newlines to preserve markdown structure
            # Strip trailing blank lines
            while description_lines and not description_lines[-1]:
                description_lines.pop()
            return '\n'.join(description_lines)
        return None

    def extract_special_section(
        self, lines: List[str], section_prefix: str, stop_sections: List[str]
    ) -> Optional[str]:
        """
        Extract a special section (Mastery, Empower, etc.) from lines,
        preserving markdown formatting.

        Args:
            lines: Lines of technique text
            section_prefix: Section prefix (e.g., 'Mastery -')
            stop_sections: List of section prefixes that stop collection

        Returns:
            Section text with markdown formatting or None
        """
        section_lines = []

        for i, line in enumerate(lines):
            # Normalize en-dashes (–) to regular hyphens (-) for comparison
            normalized_line = line.strip().replace('–', '-')
            if normalized_line.startswith(section_prefix):
                # Add first line without the prefix
                # Use normalized line to extract content after prefix
                first_line = normalized_line[len(section_prefix) :].strip()
                if first_line:
                    section_lines.append(first_line)

                # Continue collecting section lines
                j = i + 1
                blank_line_count = 0

                while j < len(lines):
                    next_line = lines[j]
                    stripped_next_line = next_line.strip()
                    # Normalize en-dashes for stop section detection too
                    normalized_next_line = stripped_next_line.replace('–', '-')

                    # Stop at special sections or next technique
                    if any(
                        normalized_next_line.startswith(sec)
                        for sec in stop_sections
                    ):
                        break
                    if normalized_next_line.startswith('##'):
                        break

                    # Handle blank lines for paragraph separation
                    if not stripped_next_line:
                        blank_line_count += 1
                        # Add blank line for paragraph break (but only one)
                        if blank_line_count == 1 and section_lines:
                            section_lines.append('')
                    else:
                        blank_line_count = 0
                        section_lines.append(stripped_next_line)

                    j += 1
                break

        if section_lines:
            # Strip trailing blank lines
            while section_lines and not section_lines[-1]:
                section_lines.pop()
            return '\n'.join(section_lines)
        return None

    def parse_technique_name(self, name_line: str) -> tuple[str, str, str]:
        """
        Parse technique name to extract full name, Japanese name, and
        English name.

        The format is typically: "JAPANESE NAME (ENGLISH NAME)"
        Examples:
        - "BUNSHIN NO JUTSU (DUPLICATION TECHNIQUE)"
        - "ADVANCED SEAL BAKUDAN (ADVANCED SEAL: BOMB)"

        Sometimes the markdown has extra text like:
        - "KETSUKAI HOUJIN (JOINT SEAL SQUARE BIND) Fuinjutsu"

        Args:
            name_line: Line containing technique name (usually from ## header)

        Returns:
            Tuple of (full_name, japanese_name, english_name)
            - full_name: Complete name as it appears in markdown (with parentheses)
            - japanese_name: The Japanese portion before parentheses
            - english_name: The English portion inside parentheses
        """
        # Remove markdown header markers
        name_line = name_line.lstrip('#').strip()

        # Remove trailing technique type keywords that sometimes appear on
        # the same line. Common patterns: "Fuinjutsu", etc.
        type_keywords = [
            r'\s+Fuinjutsu\s*$',
            r'\s+Ninjutsu\s*(\([^)]+\))?\s*(\[[^\]]+\])?\s*$',
            r'\s+Taijutsu\s*(\([^)]+\))?\s*(\[[^\]]+\])?\s*$',
            r'\s+Genjutsu\s*(\([^)]+\))?\s*(\[[^\]]+\])?\s*$',
            r'\s+Chakra Control\s*(\([^)]+\))?\s*$',
            r'\s+Training\s*$',
            r'\s+Hijutsu/Kinjutsu\s*$',
        ]
        for pattern in type_keywords:
            name_line = re.sub(pattern, '', name_line)

        # Try to match pattern: "JAPANESE NAME (ENGLISH NAME)"
        match = re.match(r'^(.+?)\s*\((.+?)\)\s*$', name_line)

        if match:
            japanese_name = match.group(1).strip()
            english_name = match.group(2).strip()
            # Full name includes the parentheses (complete original format)
            full_name = name_line.strip()
        else:
            # No parentheses found, use entire name for all fields
            full_name = name_line.strip()
            japanese_name = full_name
            english_name = ''

        return full_name, japanese_name, english_name

    def extract_descriptors(self, type_line: str) -> List[str]:
        """
        Extract descriptors from type line.

        Args:
            type_line: Line containing technique type

        Returns:
            List of descriptors
        """
        descriptors = re.findall(r'\[([^\]]+)\]', type_line)
        if descriptors:
            all_descriptors = []
            for descriptor_group in descriptors:
                all_descriptors.extend(
                    [d.strip() for d in descriptor_group.split(',')]
                )
            return all_descriptors
        return []

    def print_statistics(self, techniques: List[Dict]):
        """
        Print statistics about parsed techniques.

        Args:
            techniques: List of parsed techniques
        """
        if not techniques:
            print('No techniques to analyze.')
            return

        print('\n' + '=' * 70)
        print('STATISTICS')
        print('=' * 70)

        # Count field coverage
        field_counts: dict[str, int] = {}
        for tech in techniques:
            for key, value in tech.items():
                if value and value != '' and value != []:
                    field_counts[key] = field_counts.get(key, 0) + 1

        print('\nField coverage (non-empty values):')
        important_fields = [
            'subtype',
            'descriptors',
            'learn_successes',
            'perform',
            'mastery',
            'material_focus',
            'empower',
            'description',
            'effect',
            'cr',
            'defensive_maneuver',
            'requires',
            'expendable_component',
            'scribe',
            'xp_cost',
            'seal_slots',
        ]
        for field in important_fields:
            count = field_counts.get(field, 0)
            percentage = (count / len(techniques)) * 100
            print(
                f'  {field:25s}: {count:3d}/{len(techniques)} '
                f'({percentage:5.1f}%)'
            )

        # Sample technique
        print('\n' + '=' * 70)
        print('Sample technique: ' + techniques[0]['name'])
        print('=' * 70)
        sample = techniques[0]
        display_fields = [
            'name',
            'type',
            'subtype',
            'rank',
            'complexity',
            'learn_dc',
            'learn_successes',
            'perform',
            'perform_dc',
            'time',
            'components',
            'cost',
            'descriptors',
            'effect',
            'cr',
        ]
        for key in display_fields:
            if key in sample and sample[key]:
                print(f'  {key:18s}: {sample[key]}')
