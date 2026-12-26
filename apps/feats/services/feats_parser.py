"""Parse the reviewed feat Markdown into ordered JSON-ready rows."""

import re
from pathlib import Path


class FeatsParser:
    PAGE = re.compile(r'<!--\s*page:\s*(\d+)\s*-->')
    FIELDS = ('Prerequisite', 'Benefit', 'Special', 'Normal')
    LABEL = re.compile(r'\b(?:Pre-?requisite|Benefit|Special|Normal)s?:')

    def parse(self, path: Path) -> list[dict]:
        rows = []
        seen = set()
        page = None
        blocks = path.read_text(encoding='utf-8').split('\n## ')
        for index, block in enumerate(blocks, 1):
            # Markers inside a block set the page of the headings after it.
            block_page = page
            markers = self.PAGE.findall(block)
            if markers:
                page = int(markers[-1])
            if index == 1 and not block.startswith('## '):
                continue
            if index == 1:
                block = block.removeprefix('## ')
            lines = block.split('\n')
            if not lines[0].strip():
                continue
            name = lines[0].lstrip('#').strip()
            if name.upper() in seen:
                raise ValueError(
                    f'{path}: duplicate heading {name!r} at block {index}'
                )
            seen.add(name.upper())
            try:
                row = self.parse_item(name, lines)
            except ValueError as exc:
                raise ValueError(f'{path}: {name!r}: {exc}') from exc
            if block_page is not None:
                row['page'] = block_page
            rows.append(row)

        print(f'Parsed {len(rows)} Feats from markdown')
        return rows

    def parse_item(self, item_name: str, lines: list[str]) -> dict:
        """Preserve paragraph breaks and output fields in catalog order."""
        fields = {label: [] for label in self.FIELDS}
        current = None
        for raw in lines[1:]:
            line = raw.strip()
            if self.PAGE.fullmatch(line):
                continue
            if line.startswith('##'):
                break
            label, separator, value = line.partition(':')
            is_field = bool(separator) and label in fields
            if is_field and fields[label]:
                raise ValueError(f'repeated {label}, is a heading missing?')
            if self.LABEL.search(value if is_field else line):
                raise ValueError(f'misplaced label in {line[:80]!r}')
            if is_field:
                current = fields[label] = [value.strip()]
            elif current is not None and (line or current[-1]):
                current.append(line)

        return {
            'name': item_name,
            **{
                label.lower(): '\n'.join(content).strip()
                for label, content in fields.items()
            },
        }

    def print_statistics(self, items: list[dict]):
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
                if value:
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

        print('\n' + '=' * 70)
        print('Sample item: ' + items[0].get('name', 'Unknown'))
        print('=' * 70)
        for key, value in items[0].items():
            if value:
                display_value = str(value)
                if len(display_value) > 60:
                    display_value = display_value[:57] + '...'
                print(f'  {key:18s}: {display_value}')
