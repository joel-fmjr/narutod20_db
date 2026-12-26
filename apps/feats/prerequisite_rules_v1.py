"""Prerequisite rules used by migration 0006 and the live catalog.

Keep this version stable for historical databases. Version incompatible changes.
"""
import re
from dataclasses import dataclass
from typing import NamedTuple

from django.db import models


def normalize_name(value: str) -> str:
    return ' '.join(value.split()).casefold()


class RequirementType(models.TextChoices):
    SKILL_RANK = 'skill_rank', 'Skill rank'
    ABILITY_SCORE = 'ability_score', 'Ability score'
    BASE_ATTACK_BONUS = 'base_attack_bonus', 'Base attack bonus'
    CHAKRA_POOL = 'chakra_pool', 'Chakra pool'
    CLASS_ABILITY = 'class_ability', 'Class ability'
    CLASS_LEVEL = 'class_level', 'Class level'
    CHARACTER_LEVEL = 'character_level', 'Character level'
    BLOODLINE = 'bloodline', 'Bloodline'
    TECHNIQUE = 'technique', 'Technique'
    FEAT_GROUP = 'feat_group', 'Feat group'
    FREE_TEXT = 'free_text', 'Free text'


_ABILITY_NAMES = {
    'str': 'Strength',
    'strength': 'Strength',
    'dex': 'Dexterity',
    'dexterity': 'Dexterity',
    'con': 'Constitution',
    'constitution': 'Constitution',
    'int': 'Intelligence',
    'intelligence': 'Intelligence',
    'wis': 'Wisdom',
    'wisdom': 'Wisdom',
    'cha': 'Charisma',
    'charisma': 'Charisma',
}


@dataclass(frozen=True)
class ParsedRequirement:
    type: str
    name: str
    value: int | None
    raw_text: str


def split_prerequisite_text(text: str) -> list[str]:
    """
    Split comma-separated prerequisite text without splitting inside parens.
    """
    clauses = []
    current = []
    depth = 0

    for char in text:
        if char == '(':
            depth += 1
        elif char == ')' and depth:
            depth -= 1

        if char == ',' and depth == 0:
            clause = ''.join(current).strip()
            if clause:
                clauses.append(clause)
            current = []
            continue

        current.append(char)

    clause = ''.join(current).strip()
    if clause:
        clauses.append(clause)

    return clauses


def parse_non_feat_requirement(raw_text: str) -> ParsedRequirement:
    clean = raw_text.strip().rstrip('.')
    req_type = RequirementType

    ability_match = re.fullmatch(
        r'(Str|Strength|Dex|Dexterity|Con|Constitution|Int|Intelligence|Wis|Wisdom|Cha|Charisma)\s+(\d+)\+?',
        clean,
        flags=re.IGNORECASE,
    )
    if ability_match:
        return ParsedRequirement(
            type=req_type.ABILITY_SCORE,
            name=_ABILITY_NAMES[ability_match.group(1).casefold()],
            value=int(ability_match.group(2)),
            raw_text=raw_text,
        )

    bab_match = re.fullmatch(
        r'(?:base attack bonus|bab)\s*\+?(\d+)\+?',
        clean,
        flags=re.IGNORECASE,
    )
    if bab_match:
        return ParsedRequirement(
            type=req_type.BASE_ATTACK_BONUS,
            name='Base attack bonus',
            value=int(bab_match.group(1)),
            raw_text=raw_text,
        )

    skill_match = re.fullmatch(
        r'(.+?)\s+(\d+)\s+ranks?',
        clean,
        flags=re.IGNORECASE,
    )
    if skill_match:
        return ParsedRequirement(
            type=req_type.SKILL_RANK,
            name=skill_match.group(1).strip(),
            value=int(skill_match.group(2)),
            raw_text=raw_text,
        )

    chakra_match = re.fullmatch(
        r'Chakra Pool\s+(\d+)\+?',
        clean,
        flags=re.IGNORECASE,
    )
    if chakra_match:
        return ParsedRequirement(
            type=req_type.CHAKRA_POOL,
            name='Chakra Pool',
            value=int(chakra_match.group(1)),
            raw_text=raw_text,
        )

    character_level_match = re.fullmatch(
        r'(?:heroic character level|character level)\s+(\d+)(?:st|nd|rd|th)?\+?',
        clean,
        flags=re.IGNORECASE,
    )
    if character_level_match:
        return ParsedRequirement(
            type=req_type.CHARACTER_LEVEL,
            name='Character level',
            value=int(character_level_match.group(1)),
            raw_text=raw_text,
        )

    class_level_match = re.search(
        r'(?:at least\s+)?(\d+|one|two|three)\s+levels?\s+in\s+the\s+(.+?)\s+class',
        clean,
        flags=re.IGNORECASE,
    )
    if class_level_match:
        number_words = {'one': 1, 'two': 2, 'three': 3}
        value_text = class_level_match.group(1).casefold()
        value = (
            number_words[value_text]
            if value_text in number_words
            else int(value_text)
        )
        return ParsedRequirement(
            type=req_type.CLASS_LEVEL,
            name=class_level_match.group(2).strip(),
            value=value,
            raw_text=raw_text,
        )

    if re.search(r'\bclass ability\b|\bability\b', clean, flags=re.IGNORECASE):
        return ParsedRequirement(
            type=req_type.CLASS_ABILITY,
            name=clean,
            value=None,
            raw_text=raw_text,
        )

    if re.fullmatch(
        r'any\s+\d+\s+.+?\s+feats?|any\s+.+?\s+feat',
        clean,
        flags=re.IGNORECASE,
    ):
        return ParsedRequirement(
            type=req_type.FEAT_GROUP,
            name=clean,
            value=None,
            raw_text=raw_text,
        )

    if 'bloodline' in clean.casefold():
        return ParsedRequirement(
            type=req_type.BLOODLINE,
            name=clean,
            value=None,
            raw_text=raw_text,
        )

    return ParsedRequirement(
        type=req_type.FREE_TEXT,
        name=clean,
        value=None,
        raw_text=raw_text,
    )


class Link(NamedTuple):
    required_feat_id: int | None
    order: int
    raw_text: str


class Requirement(NamedTuple):
    order: int
    raw_text: str
    type: str
    name: str
    value: int | None


def derive(feat, feat_lookup):
    """Resolve against the final catalog, including unsaved dry-run entries."""
    prerequisite = feat.prerequisite.strip()
    if not prerequisite or prerequisite.casefold() in {'none', 'n/a'}:
        return [], []

    seen_required_feats = set()
    requirements = []
    feat_links = []

    for order, clause in enumerate(split_prerequisite_text(prerequisite)):
        raw_text = clause.strip()
        if len(raw_text) > 255:
            raise ValueError(
                f'{feat.name}: prerequisite exceeds 255 characters: {raw_text}'
            )
        lookup_key = normalize_name(raw_text.rstrip('.'))
        required_feat = feat_lookup.get(lookup_key)

        if required_feat and lookup_key != normalize_name(feat.name):
            if lookup_key in seen_required_feats:
                continue

            seen_required_feats.add(lookup_key)
            feat_links.append(
                Link(
                    required_feat_id=required_feat.pk,
                    raw_text=raw_text,
                    order=order,
                )
            )
            continue

        parsed = parse_non_feat_requirement(raw_text)
        if parsed.value is not None and parsed.value > 2_147_483_647:
            raise ValueError(
                f'{feat.name}: requirement value out of range: {raw_text}'
            )
        requirements.append(
            Requirement(
                type=parsed.type,
                name=parsed.name,
                value=parsed.value,
                raw_text=parsed.raw_text,
                order=order,
            )
        )

    return feat_links, requirements
