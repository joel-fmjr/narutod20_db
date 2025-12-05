#!/usr/bin/env python3
"""
NarutoD20 Technique Extractor
Extracts techniques from the PDF and saves them to a SQLite database.
"""

import re
import sqlite3
import subprocess
import json
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Technique:
    """Represents a single technique from NarutoD20"""

    name: str
    japanese_name: str = ''
    english_name: str = ''
    type: str = (
        ''  # Ninjutsu, Taijutsu, Genjutsu, Chakra Control, Fuinjutsu, Kenjutsu
    )
    subtype: str = ''  # Katon, Suiton, Fuuton, Doton, Raiton, etc.
    tags: list = field(
        default_factory=list
    )  # [Fire], [Water], [Electric], etc.
    requirements: str = ''
    rank_number: int = 0
    rank_letter: str = ''  # E, D, C, B, A, S
    learn_dc: int = 0
    learn_successes: int = 0
    perform_requirement: int = 0
    perform_dc: int = 0
    time: str = ''
    components: str = ''
    range: str = ''
    target: str = ''
    area: str = ''
    effect: str = ''
    duration: str = ''
    save: str = ''
    chakra_resistance: str = ''  # CR: Yes/No
    cost: str = ''
    description: str = ''
    mastery: str = ''
    empower: str = ''
    material_focus: str = ''
    raw_text: str = ''


def extract_pdf_text(pdf_path: str, start_page: int, end_page: int) -> str:
    """Extract text from PDF using pdftotext"""
    result = subprocess.run(
        [
            'pdftotext',
            '-f',
            str(start_page),
            '-l',
            str(end_page),
            pdf_path,
            '-',
        ],
        capture_output=True,
        text=True,
    )
    return result.stdout


def parse_name(name_line: str) -> tuple[str, str, str]:
    """Parse the technique name line into Japanese and English names"""
    # Pattern: JAPANESE NAME (ENGLISH NAME) or just NAME
    match = re.match(
        r'^([A-Z][A-Z\s\'\-]+)\s*\(([^)]+)\)\s*$', name_line.strip()
    )
    if match:
        japanese = match.group(1).strip()
        english = match.group(2).strip()
        return name_line.strip(), japanese, english
    return name_line.strip(), name_line.strip(), ''


def parse_type_line(type_line: str) -> tuple[str, str, list, str]:
    """Parse the type line to extract type, subtype, tags, and requirements"""
    type_line = type_line.strip()

    # Extract tags like [Fire], [Water], etc.
    tags = re.findall(r'\[([^\]]+)\]', type_line)
    type_line_clean = re.sub(r'\s*\[[^\]]+\]', '', type_line)

    # Extract requirements (text after "Requires" - can be complex with nested parens)
    requirements = ''
    # Handle requirements that might contain parentheses inside
    req_match = re.search(
        r';?\s*Requires\s+([^;]+?)(?:;|$)', type_line_clean, re.IGNORECASE
    )
    if req_match:
        requirements = req_match.group(1).strip()
        # Remove trailing parenthesis if it's just closing the outer one
        requirements = re.sub(r'\)$', '', requirements).strip()
        type_line_clean = re.sub(
            r';?\s*Requires\s+[^;]+', '', type_line_clean, flags=re.IGNORECASE
        )

    # Also check for (Requires ...) pattern
    req_match2 = re.search(
        r'\(\s*Requires\s+([^)]+)\)', type_line_clean, re.IGNORECASE
    )
    if req_match2:
        requirements = req_match2.group(1).strip()
        type_line_clean = re.sub(
            r'\s*\(\s*Requires\s+[^)]+\)',
            '',
            type_line_clean,
            flags=re.IGNORECASE,
        )

    # Known main types in order of specificity
    known_types = [
        'Chakra Control',
        'Chakra',
        'Ninjutsu',
        'Taijutsu',
        'Genjutsu',
        'Fuinjutsu',
        'Kenjutsu',
        'Bukijutsu',
    ]

    main_type = ''
    subtype = ''

    # Check for known types
    for kt in known_types:
        if type_line_clean.lower().startswith(kt.lower()):
            main_type = kt
            break

    # If no known type found, take the first word
    if not main_type:
        parts = type_line_clean.strip().split()
        main_type = parts[0] if parts else ''

    # Extract subtype from parentheses
    # Pattern: Type (Subtype) or Type (Subtype; Body)
    # First, look for elemental subtypes: Katon, Suiton, Fuuton, Doton, Raiton, Hyouton
    subtype_match = re.search(
        r'\((Katon|Suiton|Fuuton|Doton|Raiton|Hyouton|Mokuton|Youton|Jiton|Shakuton|Futton|Bakuton|Shouton)',
        type_line_clean,
    )
    if subtype_match:
        subtype = subtype_match.group(1)
    else:
        # Check for other subtypes in parentheses after the main type
        after_type = type_line_clean[len(main_type) :].strip()
        paren_match = re.match(r'\(([^;)]+)', after_type)
        if paren_match:
            potential_subtype = paren_match.group(1).strip()
            # Filter out things that look like requirements
            if (
                not potential_subtype.lower().startswith('requires')
                and len(potential_subtype) < 30
            ):
                # Check for Genjutsu subtypes
                if potential_subtype in [
                    'Compulsion',
                    'Phantasm',
                    'Pattern',
                    'Figment',
                    'Glamer',
                    'Shadow',
                ]:
                    subtype = potential_subtype
                # Check for Taijutsu subtypes
                elif potential_subtype in ['Strike', 'Counter', 'Rush']:
                    subtype = potential_subtype
                # Check for Body/Spirit variants
                elif potential_subtype in ['Body', 'Spirit']:
                    subtype = potential_subtype
                # Check for Doujutsu
                elif potential_subtype in [
                    'Doujutsu',
                    'Sharingan',
                    'Byakugan',
                    'Rinnegan',
                ]:
                    subtype = potential_subtype
                # Advanced Seal
                elif 'Advanced Seal' in potential_subtype:
                    subtype = 'Advanced Seal'
                else:
                    # Default: take it as subtype if it looks like a single word or known pattern
                    if re.match(r'^[A-Z][a-z]+$', potential_subtype):
                        subtype = potential_subtype

    return main_type, subtype, tags, requirements


def parse_rank_line(rank_text: str) -> tuple[int, str, int, int, int, int]:
    """Parse rank information"""
    # Pattern: Rank: 3 (C); Learn DC: 15, 2 successes; Perform: 4 (DC 16)
    rank_num = 0
    rank_letter = ''
    learn_dc = 0
    learn_successes = 0
    perform_req = 0
    perform_dc = 0

    # Rank number and letter
    rank_match = re.search(r'Rank:\s*(\d+)\s*\(([EDCBAS])\)', rank_text)
    if rank_match:
        rank_num = int(rank_match.group(1))
        rank_letter = rank_match.group(2)

    # Learn DC and successes
    learn_match = re.search(
        r'Learn DC:\s*(\d+),?\s*(\d+)\s*success', rank_text
    )
    if learn_match:
        learn_dc = int(learn_match.group(1))
        learn_successes = int(learn_match.group(2))

    # Perform requirements
    perform_match = re.search(r'Perform:\s*(\d+)\s*\(DC\s*(\d+)\)', rank_text)
    if perform_match:
        perform_req = int(perform_match.group(1))
        perform_dc = int(perform_match.group(2))

    return (
        rank_num,
        rank_letter,
        learn_dc,
        learn_successes,
        perform_req,
        perform_dc,
    )


def parse_technique_block(block: str) -> Optional[Technique]:
    """Parse a single technique block into a Technique object"""
    lines = [
        l for l in block.strip().split('\n') if l.strip()
    ]  # Remove empty lines
    if len(lines) < 3:
        return None

    tech = Technique(name='', raw_text=block)

    # First line is the name
    tech.name, tech.japanese_name, tech.english_name = parse_name(lines[0])

    # Second line is the type (skip any empty lines)
    type_line_idx = 1
    while type_line_idx < len(lines) and not lines[type_line_idx].strip():
        type_line_idx += 1

    if type_line_idx < len(lines):
        (
            tech.type,
            tech.subtype,
            tech.tags,
            tech.requirements,
        ) = parse_type_line(lines[type_line_idx])

    # Join remaining lines for parsing
    content = '\n'.join(lines[type_line_idx:])

    # Parse rank line (might span multiple lines due to PDF extraction)
    rank_text = ''
    for i, line in enumerate(lines[type_line_idx:]):
        if 'Rank:' in line:
            # Capture this line and potentially more for continuation
            rank_text = ' '.join(
                lines[type_line_idx + i : type_line_idx + i + 3]
            )
            break

    if rank_text:
        (
            tech.rank_number,
            tech.rank_letter,
            tech.learn_dc,
            tech.learn_successes,
            tech.perform_requirement,
            tech.perform_dc,
        ) = parse_rank_line(rank_text)

    # Extract other fields using regex
    time_match = re.search(r'Time:\s*([^;]+?)(?:;|$)', content)
    if time_match:
        tech.time = time_match.group(1).strip()

    comp_match = re.search(r'Components:\s*([^;]+?)(?:;|$)', content)
    if comp_match:
        tech.components = comp_match.group(1).strip()

    range_match = re.search(r'Range:\s*([^;]+?)(?:;|$)', content)
    if range_match:
        tech.range = range_match.group(1).strip()

    target_match = re.search(r'Target:\s*([^;]+?)(?:;|$)', content)
    if target_match:
        tech.target = target_match.group(1).strip()

    area_match = re.search(r'Area:\s*([^;]+?)(?:;|$)', content)
    if area_match:
        tech.area = area_match.group(1).strip()

    effect_match = re.search(r'Effect:\s*([^;]+?)(?:;|$)', content)
    if effect_match:
        tech.effect = effect_match.group(1).strip()

    duration_match = re.search(r'Duration:\s*([^;]+?)(?:;|$)', content)
    if duration_match:
        tech.duration = duration_match.group(1).strip()

    save_match = re.search(r'Save:\s*([^;]+?)(?:;|$)', content)
    if save_match:
        tech.save = save_match.group(1).strip()

    cr_match = re.search(r'CR:\s*([^;]+?)(?:;|$)', content)
    if cr_match:
        tech.chakra_resistance = cr_match.group(1).strip()

    cost_match = re.search(r'Cost:\s*([^;\n]+)', content)
    if cost_match:
        tech.cost = cost_match.group(1).strip()

    # Extract description (text after the stat block until Mastery/Empower/Material Focus)
    desc_start = content.find('Cost:')
    if desc_start != -1:
        desc_text = content[desc_start:]
        # Find the end of the cost line
        cost_end = desc_text.find('\n')
        if cost_end != -1:
            desc_text = desc_text[cost_end + 1 :].strip()

            # Remove Mastery, Empower, and Material Focus sections
            mastery_match = re.search(r'\nMastery\s*[–-]', desc_text)
            empower_match = re.search(r'\nEmpower\s*[–-]', desc_text)
            material_match = re.search(r'\nMaterial Focus\s*[–-]', desc_text)

            end_idx = len(desc_text)
            for match in [mastery_match, empower_match, material_match]:
                if match and match.start() < end_idx:
                    end_idx = match.start()

            tech.description = desc_text[:end_idx].strip()

            # Extract Mastery
            if mastery_match:
                mastery_end = len(desc_text)
                for match in [empower_match, material_match]:
                    if (
                        match
                        and match.start() > mastery_match.start()
                        and match.start() < mastery_end
                    ):
                        mastery_end = match.start()
                tech.mastery = desc_text[
                    mastery_match.end() : mastery_end
                ].strip()

            # Extract Empower
            if empower_match:
                empower_end = len(desc_text)
                for match in [mastery_match, material_match]:
                    if (
                        match
                        and match.start() > empower_match.start()
                        and match.start() < empower_end
                    ):
                        empower_end = match.start()
                tech.empower = desc_text[
                    empower_match.end() : empower_end
                ].strip()

            # Extract Material Focus
            if material_match:
                tech.material_focus = desc_text[material_match.end() :].strip()

    return tech if tech.name else None


def split_into_techniques(text: str) -> list[str]:
    """Split the extracted text into individual technique blocks"""
    # First, clean up page breaks
    text = re.sub(r'\f', '\n\n', text)

    # Normalize multiple newlines
    text = re.sub(r'\n{3,}', '\n\n', text)

    # Handle technique names that span multiple lines by joining them
    # Pattern: ALL CAPS line followed by another ALL CAPS line with closing paren
    text = re.sub(
        r'([A-Z][A-Z\'\-\s]+)\n([A-Z][A-Z\'\-\s]*\))\n', r'\1 \2\n', text
    )

    # Techniques start with an ALL CAPS name (Japanese) followed by (English Name)
    # The English name ends with a closing parenthesis
    # Pattern: Line starting with ALL CAPS, containing parentheses with English name
    pattern = r'\n(?=[A-Z][A-Z\'\-\s]+\([A-Z][A-Za-z\s\'\-]+\)\n)'

    # Split by technique headers
    blocks = re.split(pattern, text)

    # Filter and clean blocks
    valid_blocks = []
    for block in blocks:
        block = block.strip()

        # Must start with an ALL CAPS name with (English Name)
        if not re.match(r'^[A-Z][A-Z\'\-\s]+\([A-Z][A-Za-z\s\'\-]+\)', block):
            continue

        # Must be long enough to contain actual technique data
        if len(block) < 50:
            continue

        # Skip cross-reference entries (just "See X technique")
        if re.search(
            r'^[A-Z][A-Z\'\-\s]+\([^)]+\)\s*\n\s*(Ninjutsu|Taijutsu|Genjutsu|Fuinjutsu|Chakra)[^\n]*\n\s*See\s+',
            block,
        ):
            continue

        valid_blocks.append(block)

    return valid_blocks


def create_database(db_path: str):
    """Create the SQLite database schema"""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS techniques (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            japanese_name TEXT,
            english_name TEXT,
            type TEXT,
            subtype TEXT,
            tags TEXT,
            requirements TEXT,
            rank_number INTEGER,
            rank_letter TEXT,
            learn_dc INTEGER,
            learn_successes INTEGER,
            perform_requirement INTEGER,
            perform_dc INTEGER,
            time TEXT,
            components TEXT,
            range TEXT,
            target TEXT,
            area TEXT,
            effect TEXT,
            duration TEXT,
            save TEXT,
            chakra_resistance TEXT,
            cost TEXT,
            description TEXT,
            mastery TEXT,
            empower TEXT,
            material_focus TEXT,
            raw_text TEXT,
            UNIQUE(name)
        )
    """
    )

    # Create indexes for common filters
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_type ON techniques(type)')
    cursor.execute(
        'CREATE INDEX IF NOT EXISTS idx_rank_letter ON techniques(rank_letter)'
    )
    cursor.execute(
        'CREATE INDEX IF NOT EXISTS idx_rank_number ON techniques(rank_number)'
    )
    cursor.execute(
        'CREATE INDEX IF NOT EXISTS idx_subtype ON techniques(subtype)'
    )

    conn.commit()
    return conn


def insert_technique(conn: sqlite3.Connection, tech: Technique):
    """Insert a technique into the database"""
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT OR REPLACE INTO techniques (
            name, japanese_name, english_name, type, subtype, tags, requirements,
            rank_number, rank_letter, learn_dc, learn_successes, perform_requirement,
            perform_dc, time, components, range, target, area, effect, duration,
            save, chakra_resistance, cost, description, mastery, empower, 
            material_focus, raw_text
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
        (
            tech.name,
            tech.japanese_name,
            tech.english_name,
            tech.type,
            tech.subtype,
            json.dumps(tech.tags),
            tech.requirements,
            tech.rank_number,
            tech.rank_letter,
            tech.learn_dc,
            tech.learn_successes,
            tech.perform_requirement,
            tech.perform_dc,
            tech.time,
            tech.components,
            tech.range,
            tech.target,
            tech.area,
            tech.effect,
            tech.duration,
            tech.save,
            tech.chakra_resistance,
            tech.cost,
            tech.description,
            tech.mastery,
            tech.empower,
            tech.material_focus,
            tech.raw_text,
        ),
    )
    conn.commit()


def main():
    pdf_path = '/mnt/user-data/uploads/NarutoD20_Redux_v1_3.pdf'
    db_path = '/home/claude/narutod20_techniques.db'

    print('Extracting text from PDF...')
    text = extract_pdf_text(pdf_path, 113, 310)

    print('Splitting into technique blocks...')
    blocks = split_into_techniques(text)
    print(f'Found {len(blocks)} potential technique blocks')

    print('Creating database...')
    conn = create_database(db_path)

    print('Parsing techniques...')
    success_count = 0
    failed_blocks = []

    for i, block in enumerate(blocks):
        try:
            tech = parse_technique_block(block)
            if tech and tech.name:
                insert_technique(conn, tech)
                success_count += 1
                if success_count % 50 == 0:
                    print(f'  Processed {success_count} techniques...')
        except Exception as e:
            failed_blocks.append((i, block[:100], str(e)))

    conn.close()

    print(f'\nDone! Successfully extracted {success_count} techniques')
    print(f'Database saved to: {db_path}')

    if failed_blocks:
        print(f'\n{len(failed_blocks)} blocks failed to parse:')
        for idx, preview, error in failed_blocks[:5]:
            print(f'  Block {idx}: {preview}... - Error: {error}')


if __name__ == '__main__':
    main()
