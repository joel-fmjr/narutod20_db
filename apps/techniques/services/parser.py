"""Read reviewed technique entries in source order, one file at a time."""

import re
from dataclasses import dataclass
from pathlib import Path

TECHNIQUE_TYPES = (
    'Chakra Control',
    'Fuinjutsu',
    'Genjutsu',
    'Ninjutsu',
    'Taijutsu',
    'Training',
)
TYPE_LINE = re.compile(
    rf"^({'|'.join(TECHNIQUE_TYPES)})(?=\s*[\[(]|\s+Rank[: ]|$)"
)
INLINE_TYPE = re.compile(
    rf"\s+(?P<type>{'|'.join(TECHNIQUE_TYPES)}|Hijutsu/Kinjutsu)"
    r'(?:\s*\(.*\))?(?:\s*\[[^\]]+\])*$'
)

STAT_KEYWORDS = (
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
)
SECTION_PREFIXES = (
    '##',
    'Material Focus -',
    'Empower -',
    'Mastery -',
    'Defensive Maneuver',
    'Expendable Component',
    'Scribe -',
    'XP Cost -',
    'Seal Slots:',
)


@dataclass(frozen=True)
class TechniqueParser:
    """Fixed-type format. Other formats specialize how the type line is read."""

    technique_type: str

    def parse(self, path: Path) -> list[dict]:
        """Keep duplicate detection local to this source, even when parsers are reused."""
        rows = []
        pages = {}
        try:
            for lines, page in self._technique_blocks(path):
                self._split_heading(lines, page)
                name, japanese, english = self.parse_technique_name(lines[0])
                key = name.upper()
                if key in pages:
                    raise ValueError(
                        f'duplicate heading {name!r} on pages '
                        f'{pages[key]} and {page}'
                    )
                pages[key] = page
                data = {
                    'name': name,
                    'japanese_name': japanese,
                    'english_name': english,
                    'page': page,
                    'type': self.technique_type,
                }
                rows.append(self._parse_entry(lines, data))
        except ValueError as exc:
            raise ValueError(f'{path}: {exc}') from exc

        print(f'Parsed {len(rows)} {self.label} techniques from markdown')
        return rows

    def _parse_entry(self, lines: list[str], data: dict) -> dict:
        type_index = self._read_type(lines, data)
        stats, stats_index = self.extract_stats(lines)
        if stats:
            data.update(self.parse_stats(stats))
        # A "See ..." entry already has its own description.
        if 'description' not in data:
            data['description'] = (
                self.extract_description(lines, type_index, stats_index) or ''
            )
        self._extract_special_sections(lines, data)
        return self._create_technique_dict(data)

    @property
    def label(self) -> str:
        return self.technique_type

    def _split_heading(self, lines: list[str], page: int | None) -> None:
        """Treat a type printed in the heading like a separate type line."""
        match = INLINE_TYPE.search(lines[0])
        if not match:
            return
        declaration = match[0].strip()
        lines[0] = lines[0][: match.start()].strip()
        # Some headings repeat a bare type before a more detailed declaration.
        first = next((line.strip() for line in lines[1:] if line.strip()), '')
        if body := TYPE_LINE.match(first):
            if body[1] != match['type']:
                raise ValueError(
                    f'Conflicting types for "{lines[0]}" on page {page}: '
                    f'{match["type"]} and {body[1]}'
                )
            if declaration == match['type'] or declaration == first:
                return
        lines.insert(1, declaration)

    def _read_type(self, lines: list[str], data: dict) -> int:
        """Validate the declaration before reading statistics or prose."""
        expected = re.escape(self.technique_type)
        if self.technique_type == 'Chakra Control':
            expected = r'Chakra(?: Control)?'

        line = ''
        for index, raw in enumerate(lines[1:], 1):
            line = raw.strip()
            if not line:
                continue
            if not re.match(rf'^{expected}(?=\s*[\[(]|$)', line):
                break
            cleaned = re.sub(r'\s*\[.*?\]\s*$', '', line)
            if match := re.fullmatch(rf'{expected}\s*\((.*)\)', cleaned):
                self._parse_subtype(match[1], data)
            data['descriptors'] = self.extract_descriptors(line)
            return index

        raise ValueError(
            f'Expected {self.technique_type} for "{data["name"]}" '
            f'on page {data["page"]}, found {line!r}.'
        )

    def _parse_subtype(self, group: str, data: dict, separators: str = '[;:]'):
        first, *rest = re.split(rf'{separators}(?=\s*Requires)', group.strip())
        if first.startswith('Requires'):
            data['subtype'] = ''
            data['requires'] = first.replace('Requires', '').strip()
        else:
            data['subtype'] = first.strip()
            if rest:
                data['requires'] = rest[-1].replace('Requires', '').strip()

    def _technique_blocks(self, md_file_path: Path):
        """Capture the page at each heading, even when its text spans pages."""
        current_page = None
        entry_page = None
        lines = []
        with open(md_file_path, encoding='utf-8') as source:
            for raw in source:
                line = raw.rstrip()
                marker = re.fullmatch(
                    r'<!--\s*page:\s*(\d+)\s*-->', line.strip()
                )
                if marker:
                    current_page = int(marker[1])
                elif line.startswith('## '):
                    if lines:
                        yield lines, entry_page
                    lines = [line[3:].strip()]
                    entry_page = current_page
                elif lines:
                    lines.append(line)
        if lines:
            yield lines, entry_page

    def _extract_special_sections(self, lines: list[str], data: dict):
        for key, prefix in (
            ('mastery', 'Mastery -'),
            ('empower', 'Empower -'),
            ('defensive_maneuver', 'Defensive Maneuver'),
        ):
            text = self.extract_special_section(lines, prefix)
            if text:
                data[key] = text

        for raw in lines:
            line = raw.strip()
            if line.startswith('Material Focus -'):
                data.setdefault(
                    'material_focus',
                    line.removeprefix('Material Focus -').strip(),
                )
            elif line.startswith('Scribe -'):
                data.setdefault(
                    'scribe', line.removeprefix('Scribe -').strip()
                )
            elif line.startswith('XP Cost -'):
                data.setdefault(
                    'xp_cost', line.removeprefix('XP Cost -').strip()
                )
            elif line.startswith('Expendable Component'):
                if ' - ' in line:
                    line = line.split(' - ', 1)[1]
                elif '–' in line:
                    line = line.split('–', 1)[1]
                data.setdefault('expendable_component', line.strip())
            elif line.startswith('Seal Slots:'):
                slots = line.removeprefix('Seal Slots:').strip()
                if '. Scribe' in slots or '. XP' in slots:
                    slots = slots.split('.')[0].strip()
                else:
                    slots = slots.removesuffix('.')
                data.setdefault('seal_slots', slots)

    def _create_technique_dict(self, md_data: dict) -> dict:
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
            'type': md_data['type'],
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
            'page': md_data.get('page'),
        }

    def extract_stats(self, lines: list[str]) -> tuple[str, int]:
        """Collect continuation lines across at most one blank line."""
        for index, raw in enumerate(lines):
            if not raw.strip().startswith(('Rank:', 'Rank ')):
                continue
            parts = [raw.strip()]
            blank = False
            for raw in lines[index + 1 :]:
                line = raw.strip()
                if not line:
                    if blank:
                        break
                    blank = True
                    continue
                if line.startswith('##') or not any(
                    key in line for key in STAT_KEYWORDS
                ):
                    break
                blank = False
                parts.append(line)
            return ' '.join(parts), index
        return '', -1

    def parse_stats(self, stats_text: str) -> dict:
        """
        Parse stats from stats text.

        Args:
            stats_text: Combined stats text

        Returns:
            dictionary of parsed stats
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
        self, lines: list[str], type_line_idx: int, stats_start_idx: int
    ) -> str:
        start = (
            stats_start_idx if stats_start_idx >= 0 else type_line_idx
        ) + 1
        if not start:
            return ''
        while start < len(lines):
            line = lines[start].strip()
            if line and not any(key in line for key in STAT_KEYWORDS):
                break
            start += 1
        return self._section_text(lines[start:])

    def extract_special_section(self, lines: list[str], prefix: str) -> str:
        for index, raw in enumerate(lines):
            line = raw.strip().replace('–', '-')
            if line.startswith(prefix):
                first = line.removeprefix(prefix).strip()
                return self._section_text(lines[index + 1 :], first)
        return ''

    def _section_text(self, lines: list[str], first: str = '') -> str:
        """Preserve Markdown paragraphs until the next special section."""
        parts = [first] if first else []
        for raw in lines:
            line = raw.strip()
            if line.replace('–', '-').startswith(SECTION_PREFIXES):
                break
            if line or (parts and parts[-1]):
                parts.append(line)
        return '\n'.join(parts).strip()

    def parse_technique_name(self, name_line: str) -> tuple[str, str, str]:
        """Split the full heading into the original and translated names."""
        name_line = name_line.lstrip('#').strip()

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

    def extract_descriptors(self, type_line: str) -> list[str]:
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

    def print_statistics(self, techniques: list[dict]):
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
                if value:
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
