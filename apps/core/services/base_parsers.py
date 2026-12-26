"""
Shared base parser classes for markdown data processing.

This module provides the SimpleDataParser base class that extracts common
markdown-splitting logic for data parsers. It handles parsing markdown files
with ## headers and converting parsed data to JSON format.
"""

import re
from abc import ABC, abstractmethod
from typing import Dict, List


class SimpleDataParser(ABC):
    """
    Abstract base class for simple data parsers that process markdown files.

    This class provides common markdown parsing logic for data with a simple
    structure. Subclasses implement item-specific parsing logic.
    """

    def __init__(self, data_type: str):
        """
        Initialize parser with data type.

        Args:
            data_type: The type of data being parsed (e.g., 'Feats', 'Items')
        """
        self.data_type = data_type

    def parse_from_markdown(self, md_file_path: str) -> Dict[str, Dict]:
        """
        Parse items from markdown file.

        This method splits the markdown by ## headers and calls parse_item()
        for each block.

        Args:
            md_file_path: Path to markdown file

        Returns:
            Dictionary with item names (uppercase) as keys
        """
        items = {}

        with open(md_file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Split by item headers (## ITEM NAME)
        item_blocks = re.split(r'\n## ', content)

        for idx, block in enumerate(item_blocks):
            # For first block, remove leading "## " if present
            if idx == 0 and block.startswith('## '):
                block = block[3:]
            elif idx == 0:
                # First block before any ## headers, skip it
                continue

            lines = [line.rstrip() for line in block.split('\n')]
            if not lines or not lines[0].strip():
                continue

            # Get item name from first line
            item_name = lines[0].lstrip('#').strip()

            # Parse item data using subclass implementation
            item_data = self.parse_item(item_name, lines)

            if item_data:
                # Use uppercase name as key for matching
                key = item_name.upper()
                if key in items:
                    raise ValueError(
                        f'{md_file_path}: duplicate heading {item_name!r} '
                        f'at block {idx + 1}'
                    )
                items[key] = item_data

        print(f'Parsed {len(items)} {self.data_type} from markdown')
        return items

    @abstractmethod
    def parse_item(self, item_name: str, lines: List[str]) -> Dict:
        """
        Parse a single item from its markdown block.

        Subclasses must implement this method to extract item-specific fields.

        Args:
            item_name: Name of the item from the header
            lines: Lines of the item's markdown block

        Returns:
            Dictionary of parsed item data
        """
        pass

    def convert_to_json(self, items: Dict[str, Dict]) -> List[Dict]:
        """
        Convert parsed items to JSON format.

        Args:
            items: Dictionary of parsed items

        Returns:
            List of item dictionaries ready for JSON export
        """
        json_items = []

        for item_data in items.values():
            item = self._create_item_dict(item_data)
            json_items.append(item)

        return json_items

    @abstractmethod
    def _create_item_dict(self, parsed_data: Dict) -> Dict:
        """
        Create item dictionary from parsed data.

        Subclasses must implement this method to define the JSON structure.

        Args:
            parsed_data: Parsed item data

        Returns:
            Item dictionary with all fields for JSON export
        """
        pass

    def print_statistics(self, items: List[Dict]):
        """
        Print statistics about parsed items.

        Args:
            items: List of parsed items
        """
        if not items:
            print('No items to analyze.')
            return

        print('\n' + '=' * 70)
        print('STATISTICS')
        print('=' * 70)

        # Count field coverage
        field_counts: dict[str, int] = {}
        for item in items:
            for key, value in item.items():
                if value and value != '' and value != []:
                    field_counts[key] = field_counts.get(key, 0) + 1

        print('\nField coverage (non-empty values):')
        # Sort fields by coverage (most common first)
        sorted_fields = sorted(
            field_counts.items(), key=lambda x: x[1], reverse=True
        )
        for field, count in sorted_fields:
            percentage = (count / len(items)) * 100
            print(
                f'  {field:25s}: {count:3d}/{len(items)} ({percentage:5.1f}%)'
            )

        # Sample item
        if items:
            print('\n' + '=' * 70)
            print('Sample item: ' + items[0].get('name', 'Unknown'))
            print('=' * 70)
            sample = items[0]
            for key, value in sample.items():
                if value:
                    # Truncate long values for display
                    display_value = str(value)
                    if len(display_value) > 60:
                        display_value = display_value[:57] + '...'
                    print(f'  {key:18s}: {display_value}')
