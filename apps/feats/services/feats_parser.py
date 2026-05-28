"""
Parser for feats data from markdown format.

This module provides the FeatsParser class that parses feats from markdown
files and converts them to structured JSON format.
"""

from typing import Dict, List

from apps.core.services import SimpleDataParser


class FeatsParser(SimpleDataParser):
    """Parser for feats data."""

    def __init__(self):
        """Initialize the feats parser."""
        super().__init__('Feats')

    def parse_item(self, item_name: str, lines: List[str]) -> Dict:
        """
        Parse a single feat from its markdown block.

        Args:
            item_name: Name of the feat from the header
            lines: Lines of the feat's markdown block

        Returns:
            Dictionary of parsed feat data
        """
        feat_data = {'name': item_name}

        # Initialize fields
        current_field = None
        current_content = []
        blank_line_count = 0

        # Process lines starting from line 1 (skip the name line)
        for i in range(1, len(lines)):
            line = lines[i].strip()

            # Skip empty lines at the start of a field
            if not line and not current_content:
                continue

            # Check for field headers
            if line.startswith('Prerequisite:'):
                # Save previous field if any
                self._save_field(feat_data, current_field, current_content)
                current_field = 'prerequisite'
                current_content = [line[len('Prerequisite:') :].strip()]
                blank_line_count = 0
            elif line.startswith('Benefit:'):
                # Save previous field if any
                self._save_field(feat_data, current_field, current_content)
                current_field = 'benefit'
                current_content = [line[len('Benefit:') :].strip()]
                blank_line_count = 0
            elif line.startswith('Special:'):
                # Save previous field if any
                self._save_field(feat_data, current_field, current_content)
                current_field = 'special'
                current_content = [line[len('Special:') :].strip()]
                blank_line_count = 0
            elif line.startswith('Normal:'):
                # Save previous field if any
                self._save_field(feat_data, current_field, current_content)
                current_field = 'normal'
                current_content = [line[len('Normal:') :].strip()]
                blank_line_count = 0
            elif line.startswith('##'):
                # Next feat header, stop
                break
            elif current_field:
                # Handle blank lines for paragraph separation
                if not line:
                    blank_line_count += 1
                    # Add blank line for paragraph break (but only one)
                    if blank_line_count == 1 and current_content:
                        current_content.append('')
                else:
                    blank_line_count = 0
                    # Preserve markdown formatting by keeping the stripped line
                    current_content.append(line)

        # Save the last field
        self._save_field(feat_data, current_field, current_content)

        # Ensure all fields exist (use empty string for missing fields)
        feat_data.setdefault('prerequisite', '')
        feat_data.setdefault('benefit', '')
        feat_data.setdefault('special', '')
        feat_data.setdefault('normal', '')

        return feat_data

    def _save_field(
        self, feat_data: Dict, field_name: str, content: List[str]
    ):
        """
        Save accumulated field content to feat data, preserving markdown formatting.

        Args:
            feat_data: Dictionary to update
            field_name: Name of the field to save
            content: List of content lines
        """
        if field_name and content:
            # Strip trailing blank lines (empty strings represent paragraph breaks)
            while content and not content[-1]:
                content.pop()

            # Join with newlines to preserve markdown structure
            # Empty strings in the list will create double newlines (paragraph breaks)
            text = '\n'.join(content)
            feat_data[field_name] = text.strip()

    def _create_item_dict(self, parsed_data: Dict) -> Dict:
        """
        Create feat dictionary from parsed data.

        Args:
            parsed_data: Parsed feat data

        Returns:
            Feat dictionary with all fields for JSON export
        """
        return {
            'name': parsed_data['name'],
            'prerequisite': parsed_data.get('prerequisite', ''),
            'benefit': parsed_data.get('benefit', ''),
            'special': parsed_data.get('special', ''),
            'normal': parsed_data.get('normal', ''),
        }
