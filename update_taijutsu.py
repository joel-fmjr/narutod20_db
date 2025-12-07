#!/usr/bin/env python3
"""
Script to filter Taijutsu techniques from JSON and update with extracted markdown data.
All techniques in the markdown are Taijutsu.
"""

import json
import re
from typing import Dict, List


def parse_taijutsu_from_markdown(md_file_path: str) -> Dict[str, Dict]:
    """
    Parse Taijutsu techniques from the markdown file.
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

        if technique_name.upper() == "ISSEN NO SHIDEN (THOUSAND SWORD FLICKERINGS)":
            ...

        # Initialize technique data
        technique_data = {
            'name': technique_name,
        }

        # Find the type line (contains "Taijutsu")
        type_line = ""
        type_line_idx = -1
        for i, line in enumerate(lines[1:], 1):
            if 'Taijutsu' in line:
                type_line = line.strip()
                type_line_idx = i
                break

        if type_line:
            # Extract subtype from type_line (e.g., "(Strike)", "(Stance)", etc.)
            # Need to handle nested parentheses like "Requires Foo (a) and Bar (5)"
            # Find the content between "Taijutsu (" and the last ")" before "[" or end
            # First, remove any trailing [...] tags
            type_line_cleaned = re.sub(r'\s*\[.*?\]\s*$', '', type_line)
            # Now match from "Taijutsu (" to the end
            subtype_match = re.search(r'Taijutsu\s*\((.*)\)\s*$', type_line_cleaned)
            if subtype_match:
                subtype_full = subtype_match.group(1).strip()

                # Check if there's a "Requires" keyword anywhere in the string
                # Split by semicolon or colon followed by "Requires"
                # Use regex to split on either ; or : when followed by Requires
                parts = re.split(r'[;:](?=\s*Requires)', subtype_full)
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
                            technique_data['requires'] = part.replace('Requires', '').strip()

            # Extract tags from type_line (e.g., [Armed], [Kick], etc.)
            tags = re.findall(r'\[([^\]]+)\]', type_line)
            if tags:
                technique_data['tags'] = tags

        # Find the Rank line and extract all stats
        # Stats can be on one line or span multiple lines
        stats_text = ""
        stats_start_idx = -1

        for i, line in enumerate(lines):
            if line.strip().startswith('Rank:'):
                stats_start_idx = i
                stats_text = line.strip()

                # Continue collecting stats from next lines if they don't start a new section
                j = i + 1
                while j < len(lines):
                    next_line = lines[j].strip()
                    if not next_line or next_line.startswith('##'):
                        break
                    # Check if this is a continuation of stats (contains stat keywords)
                    if any(keyword in next_line for keyword in ['Range:', 'Target:', 'Duration:', 'Save:', 'Cost:', 'Time:', 'Components:', 'Perform:', 'Learn DC:', 'Area:']):
                        stats_text += ' ' + next_line
                        j += 1
                    else:
                        break
                break

        # Parse stats if found
        if stats_text:
            # Rank
            rank_match = re.search(r'Rank:\s*(\d+)\s*\(([A-E]|S)\)', stats_text)
            if rank_match:
                technique_data['rank'] = int(rank_match.group(1))
                technique_data['complexity'] = rank_match.group(2)

            # Learn DC and successes
            learn_dc_match = re.search(r'Learn DC:\s*(\d+)', stats_text)
            if learn_dc_match:
                technique_data['learn_dc'] = int(learn_dc_match.group(1))

            learn_succ_match = re.search(r'Learn DC:.*?(\d+)\s+success(?:es)?', stats_text)
            if learn_succ_match:
                technique_data['learn_successes'] = int(learn_succ_match.group(1))

            # Perform
            perform_match = re.search(r'Perform:\s*(\d+)', stats_text)
            if perform_match:
                technique_data['perform'] = int(perform_match.group(1))

            perform_dc_match = re.search(r'Perform:.*?\(DC\s*(\d+)\)', stats_text)
            if perform_dc_match:
                technique_data['perform_dc'] = int(perform_dc_match.group(1))

            # Other stats
            stat_patterns = {
                'time': r'Time:\s*([^;]+?)(?:;|$)',
                'components': r'Components:\s*([^;]+?)(?:;|$)',
                'range': r'Range:\s*([^;]+?)(?:;|$)',
                'target': r'Target:\s*([^;]+?)(?:;|$)',
                'duration': r'Duration:\s*([^;]+?)(?:;|$)',
                'save': r'Save:\s*([^;]+?)(?:;|$)',
                'area': r'Area:\s*([^;]+?)(?:;|$)',
                'cost': r'Cost:\s*(\d+)',
            }

            for key, pattern in stat_patterns.items():
                match = re.search(pattern, stats_text)
                if match:
                    value = match.group(1).strip()
                    if key == 'cost':
                        technique_data[key] = int(value)
                    else:
                        technique_data[key] = value

        # Extract description (everything after stats until Mastery/Material Focus/Empower or next technique)
        description_lines = []
        description_start_idx = stats_start_idx + 1 if stats_start_idx >= 0 else type_line_idx + 1

        if description_start_idx > 0:
            # Skip blank lines after stats
            while description_start_idx < len(lines) and not lines[description_start_idx].strip():
                description_start_idx += 1

            for i in range(description_start_idx, len(lines)):
                line = lines[i].strip()

                # Stop at special sections or empty lines followed by special sections
                if line.startswith('Mastery -') or line.startswith('Material Focus -') or line.startswith('Empower -'):
                    break

                if line and not line.startswith('##'):
                    description_lines.append(line)

        if description_lines:
            technique_data['description'] = ' '.join(description_lines)

        # Extract Mastery section
        mastery_lines = []
        for i, line in enumerate(lines):
            if line.strip().startswith('Mastery -'):
                mastery_lines.append(line.strip()[len('Mastery -'):].strip())
                # Continue collecting mastery lines (including blank lines until we hit another section)
                j = i + 1
                while j < len(lines):
                    next_line = lines[j].strip()
                    # Stop at headers or other special sections
                    if next_line.startswith('##') or next_line.startswith('Material Focus -') or next_line.startswith('Empower -'):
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
                technique_data['material_focus'] = line.strip()[len('Material Focus -'):].strip()
                break

        # Extract Empower section
        empower_lines = []
        for i, line in enumerate(lines):
            if line.strip().startswith('Empower -'):
                empower_lines.append(line.strip()[len('Empower -'):].strip())
                # Continue collecting empower lines (including through blank lines)
                j = i + 1
                while j < len(lines):
                    next_line = lines[j].strip()
                    # Stop at headers or other special sections
                    if next_line.startswith('##') or next_line.startswith('Material Focus -') or next_line.startswith('Mastery -'):
                        break
                    # Include the line if not blank
                    if next_line:
                        empower_lines.append(next_line)
                    j += 1
                break

        if empower_lines:
            technique_data['empower'] = ' '.join(empower_lines)

        # Use uppercase name as key for matching
        techniques[technique_name.upper()] = technique_data

    print(f"Parsed {len(techniques)} Taijutsu techniques from markdown")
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
            'type': 'Taijutsu',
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
            'area': md_data.get('area', ''),
            'duration': md_data.get('duration', ''),
            'save': md_data.get('save', ''),
            'cost': md_data.get('cost', ''),
            'description': md_data.get('description', ''),
            'mastery': md_data.get('mastery', ''),
            'material_focus': md_data.get('material_focus', ''),
            'empower': md_data.get('empower', ''),
        }

        json_techniques.append(technique)

    print(f"\nConverted {len(json_techniques)} Taijutsu techniques from markdown")

    return json_techniques


def main():
    """Main function."""
    md_file = 'data/extracted/techniques_taijutsu_extracted.md'
    output_file = 'data/json/taijutsu_updated.json'

    print("Step 1: Parsing Taijutsu from markdown...")
    md_techniques = parse_taijutsu_from_markdown(md_file)

    print("\nStep 2: Converting to JSON format...")
    json_techniques = convert_markdown_to_json(md_techniques)

    print(f"\nStep 3: Saving to {output_file}...")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(json_techniques, f, indent=2, ensure_ascii=False)

    print(f"\nDone! Extracted {len(json_techniques)} Taijutsu techniques to {output_file}")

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
        important_fields = ['subtype', 'tags', 'learn_successes', 'perform',
                          'mastery', 'material_focus', 'empower', 'description']
        for field in important_fields:
            count = field_counts.get(field, 0)
            percentage = (count / len(json_techniques)) * 100 if json_techniques else 0
            print(f"  {field:20s}: {count:3d}/{len(json_techniques)} ({percentage:5.1f}%)")

        print("\n" + "="*70)
        print("Sample technique: " + json_techniques[0]['name'])
        print("="*70)
        sample = json_techniques[0]
        for key in ['name', 'type', 'subtype', 'rank', 'complexity',
                    'learn_dc', 'learn_successes', 'perform', 'perform_dc',
                    'time', 'components', 'cost', 'tags']:
            if key in sample:
                print(f"  {key:18s}: {sample[key]}")


if __name__ == '__main__':
    main()
