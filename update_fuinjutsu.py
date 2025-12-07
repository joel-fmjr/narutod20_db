#!/usr/bin/env python3
"""
Script to filter Fuinjutsu techniques from JSON and update with extracted markdown data.
All techniques in the markdown are Fuinjutsu.
"""

import json
import re
from typing import Dict, List


def parse_fuinjutsu_from_markdown(md_file_path: str) -> Dict[str, Dict]:
    """
    Parse Fuinjutsu techniques from the markdown file.
    Returns a dictionary with technique names as keys.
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

        # First line is the technique name
        technique_name = lines[0].strip()

        # Initialize technique data
        technique_data = {
            'name': technique_name,
        }

        # Find the type line (contains "Fuinjutsu")
        type_line = ""
        type_line_idx = -1
        for i, line in enumerate(lines[1:], 1):
            if 'Fuinjutsu' in line:
                type_line = line.strip()
                type_line_idx = i
                break

        if type_line:
            # Extract everything after "Fuinjutsu" until the end of line
            # Handle nested parentheses in requires clauses
            fuinjutsu_match = re.search(
                r'Fuinjutsu\s*(.*)$',
                type_line
            )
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

                        # Check if the first part is "Requires" - if so, no subtype, only requirements
                        if parts[0].startswith('Requires'):
                            technique_data['subtype'] = ''
                            technique_data['requires'] = parts[0].replace('Requires', '').strip()
                        else:
                            # First part is the subtype
                            technique_data['subtype'] = parts[0]

                            # Extract requires clause if present in remaining parts
                            for part in parts[1:]:
                                if part.startswith('Requires'):
                                    req = part.replace('Requires', '').strip()
                                    technique_data['requires'] = req

            # Extract tags from type_line (e.g., [Fire], [Force, Sonic], etc.)
            tags = re.findall(r'\[([^\]]+)\]', type_line)
            if tags:
                # Split comma-separated tags within brackets
                all_tags = []
                for tag_group in tags:
                    all_tags.extend([t.strip() for t in tag_group.split(',')])
                technique_data['tags'] = all_tags

        # Find the Rank line and extract all stats
        # Stats can be on one line or span multiple lines
        stats_text = ""
        stats_start_idx = -1

        for i, line in enumerate(lines):
            if (line.strip().startswith('Rank:') or
                    line.strip().startswith('Rank ')):
                stats_start_idx = i
                stats_text = line.strip()

                # Continue collecting stats from next lines if they don't
                # start a new section
                j = i + 1
                while j < len(lines):
                    next_line = lines[j].strip()
                    if not next_line or next_line.startswith('##'):
                        break
                    # Check if this is a continuation of stats
                    # (contains stat keywords)
                    stat_keywords = [
                        'Range:', 'Target:', 'Duration:', 'Save:', 'Cost:',
                        'Time:', 'Components:', 'Perform:', 'Learn DC:',
                        'Area:', 'Effect:', 'CR:'
                    ]
                    if any(keyword in next_line for keyword in stat_keywords):
                        stats_text += ' ' + next_line
                        j += 1
                    else:
                        break
                break

        # Parse stats if found
        if stats_text:
            # Rank
            rank_match = re.search(r'Rank:?\s*(\d+)\s*\(([A-E]|S+)\)', stats_text)
            if rank_match:
                technique_data['rank'] = int(rank_match.group(1))
                technique_data['complexity'] = rank_match.group(2)

            # Learn DC and successes (handle typos like "seccesses")
            learn_dc_match = re.search(r'Learn DC:?\s*(\d+)', stats_text)
            if learn_dc_match:
                technique_data['learn_dc'] = int(learn_dc_match.group(1))

            learn_succ_match = re.search(
                r'Learn DC:.*?(\d+)\s+s[eu]cc?ess(?:es)?',
                stats_text
            )
            if learn_succ_match:
                technique_data['learn_successes'] = int(
                    learn_succ_match.group(1)
                )

            # Perform
            perform_match = re.search(r'Perform:?\s*(\d+)', stats_text)
            if perform_match:
                technique_data['perform'] = int(perform_match.group(1))

            perform_dc_match = re.search(
                r'Perform:.*?\(DC\s*(\d+)\)',
                stats_text
            )
            if perform_dc_match:
                technique_data['perform_dc'] = int(perform_dc_match.group(1))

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
                        # Handle variable cost (marked with *)
                        if value == '*':
                            technique_data[key] = value
                        else:
                            technique_data[key] = int(value)
                    else:
                        technique_data[key] = value

        # Extract description (everything after stats until special sections)
        description_lines = []
        description_start_idx = (stats_start_idx + 1 if stats_start_idx >= 0
                                else type_line_idx + 1)

        if description_start_idx > 0:
            # Skip blank lines after stats
            while (description_start_idx < len(lines) and
                   not lines[description_start_idx].strip()):
                description_start_idx += 1

            for i in range(description_start_idx, len(lines)):
                line = lines[i].strip()

                # Stop at special sections or empty lines followed by special
                # sections
                special_sections = [
                    'Mastery -', 'Material Focus -', 'Empower -',
                    'Defensive Maneuver', 'Expendable Component',
                    'Scribe -', 'XP Cost -', 'Seal Slots:'
                ]
                if any(line.startswith(sec) for sec in special_sections):
                    break

                if line and not line.startswith('##'):
                    description_lines.append(line)

        if description_lines:
            technique_data['description'] = ' '.join(description_lines)

        # Extract Mastery section
        mastery_lines = []
        for i, line in enumerate(lines):
            if line.strip().startswith('Mastery -'):
                mastery_lines.append(
                    line.strip()[len('Mastery -'):].strip()
                )
                # Continue collecting mastery lines
                j = i + 1
                while j < len(lines):
                    next_line = lines[j].strip()
                    # Stop at headers or other special sections
                    stop_sections = [
                        '##', 'Material Focus -', 'Empower -',
                        'Defensive Maneuver', 'Expendable Component',
                        'Scribe -', 'XP Cost -', 'Seal Slots:'
                    ]
                    if any(next_line.startswith(sec) for sec in stop_sections):
                        break
                    # Include the line even if blank (paragraph separator)
                    if next_line:
                        mastery_lines.append(next_line)
                    j += 1
                break

        if mastery_lines:
            technique_data['mastery'] = ' '.join(mastery_lines)

        # Extract Material Focus
        for line in lines:
            if line.strip().startswith('Material Focus -'):
                technique_data['material_focus'] = (
                    line.strip()[len('Material Focus -'):].strip()
                )
                break

        # Extract Expendable Component(s)
        for i, line in enumerate(lines):
            if (line.strip().startswith('Expendable Component') or
                    line.strip().startswith('Expendable Components -')):
                # Extract the component info
                comp_text = line.strip()
                # Remove the prefix
                if ' - ' in comp_text:
                    comp_text = comp_text.split(' - ', 1)[1]
                elif '–' in comp_text:
                    comp_text = comp_text.split('–', 1)[1].strip()
                technique_data['expendable_component'] = comp_text.strip()
                break

        # Extract Empower section
        empower_lines = []
        for i, line in enumerate(lines):
            if line.strip().startswith('Empower -'):
                empower_lines.append(line.strip()[len('Empower -'):].strip())
                # Continue collecting empower lines
                j = i + 1
                while j < len(lines):
                    next_line = lines[j].strip()
                    # Stop at headers or other special sections
                    stop_sections = [
                        '##', 'Material Focus -', 'Mastery -',
                        'Defensive Maneuver', 'Expendable Component',
                        'Scribe -', 'XP Cost -', 'Seal Slots:'
                    ]
                    if any(next_line.startswith(sec) for sec in stop_sections):
                        break
                    # Include the line if not blank
                    if next_line:
                        empower_lines.append(next_line)
                    j += 1
                break

        if empower_lines:
            technique_data['empower'] = ' '.join(empower_lines)

        # Extract Defensive Maneuver section
        defensive_lines = []
        for i, line in enumerate(lines):
            if line.strip().startswith('Defensive Maneuver'):
                # Extract the frequency if present
                defensive_lines.append(line.strip())
                # Continue collecting defensive maneuver lines
                j = i + 1
                while j < len(lines):
                    next_line = lines[j].strip()
                    # Stop at headers or other special sections
                    stop_sections = [
                        '##', 'Material Focus -', 'Mastery -', 'Empower -',
                        'Expendable Component', 'Scribe -', 'XP Cost -',
                        'Seal Slots:'
                    ]
                    if any(next_line.startswith(sec) for sec in stop_sections):
                        break
                    # Include the line if not blank
                    if next_line:
                        defensive_lines.append(next_line)
                    j += 1
                break

        if defensive_lines:
            technique_data['defensive_maneuver'] = ' '.join(defensive_lines)

        # Extract Scribe section
        for line in lines:
            if line.strip().startswith('Scribe -'):
                technique_data['scribe'] = (
                    line.strip()[len('Scribe -'):].strip()
                )
                break

        # Extract XP Cost
        for line in lines:
            if line.strip().startswith('XP Cost -'):
                technique_data['xp_cost'] = (
                    line.strip()[len('XP Cost -'):].strip()
                )
                break

        # Extract Seal Slots
        for line in lines:
            if line.strip().startswith('Seal Slots:'):
                seal_slots_text = line.strip()[len('Seal Slots:'):].strip()
                # Try to extract number, could be "1" or "Varies" or "1."
                seal_match = re.search(r'(\d+|Varies)', seal_slots_text)
                if seal_match:
                    technique_data['seal_slots'] = seal_match.group(1)
                break

        # Use uppercase name as key for matching
        techniques[technique_name.upper()] = technique_data

    print(f"Parsed {len(techniques)} Fuinjutsu techniques from markdown")
    return techniques


def convert_markdown_to_json(md_techniques: Dict[str, Dict]) -> List[Dict]:
    """
    Convert markdown techniques to JSON format.
    Returns ALL techniques from markdown.
    """
    json_techniques = []

    for md_data in md_techniques.values():
        # Create technique from markdown data
        technique = {
            'name': md_data['name'],
            'type': 'Fuinjutsu',
            'subtype': md_data.get('subtype', ''),
            'tags': md_data.get('tags', []),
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

        json_techniques.append(technique)

    print(f"\nConverted {len(json_techniques)} Fuinjutsu techniques")

    return json_techniques


def main():
    """Main function."""
    md_file = 'data/extracted/techniques_fuinjutsu_extracted.md'
    output_file = 'data/json/fuinjutsu_updated.json'

    print("Step 1: Parsing Fuinjutsu from markdown...")
    md_techniques = parse_fuinjutsu_from_markdown(md_file)

    print("\nStep 2: Converting to JSON format...")
    json_techniques = convert_markdown_to_json(md_techniques)

    print(f"\nStep 3: Saving to {output_file}...")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(json_techniques, f, indent=2, ensure_ascii=False)

    print(f"\nDone! Extracted {len(json_techniques)} Fuinjutsu techniques")
    print(f"to {output_file}")

    # Show statistics
    if json_techniques:
        print("\n" + "="*70)
        print("STATISTICS")
        print("="*70)

        # Count how many have each field with non-empty values
        field_counts = {}
        for tech in json_techniques:
            for key, value in tech.items():
                if value and value != '' and value != []:
                    field_counts[key] = field_counts.get(key, 0) + 1

        print("\nField coverage (non-empty values):")
        important_fields = [
            'subtype', 'tags', 'learn_successes', 'perform',
            'mastery', 'material_focus', 'empower', 'description',
            'effect', 'cr', 'defensive_maneuver', 'requires',
            'expendable_component', 'scribe', 'xp_cost', 'seal_slots'
        ]
        for field in important_fields:
            count = field_counts.get(field, 0)
            if json_techniques:
                percentage = (count / len(json_techniques)) * 100
            else:
                percentage = 0
            print(
                f"  {field:25s}: {count:3d}/{len(json_techniques)} "
                f"({percentage:5.1f}%)"
            )

        print("\n" + "="*70)
        print("Sample technique: " + json_techniques[0]['name'])
        print("="*70)
        sample = json_techniques[0]
        display_fields = [
            'name', 'type', 'subtype', 'rank', 'complexity',
            'learn_dc', 'learn_successes', 'perform', 'perform_dc',
            'time', 'components', 'cost', 'tags', 'effect', 'cr',
            'seal_slots', 'scribe'
        ]
        for key in display_fields:
            if key in sample and sample[key]:
                print(f"  {key:18s}: {sample[key]}")


if __name__ == '__main__':
    main()
