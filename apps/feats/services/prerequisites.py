"""
Utilities for deriving structured feat prerequisites from source text.
"""

import re
from collections import defaultdict
from dataclasses import dataclass

from django.db import transaction

from apps.feats import models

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
    req_type = models.FeatRequirement.RequirementType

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


def catalog():
    lookup = {}
    for feat in models.Feat.objects.all():
        key = models.normalize_name(feat.name)
        if key in lookup:
            raise ValueError(
                f'Ambiguous feat {key!r}: IDs {lookup[key].pk}, {feat.pk}'
            )
        lookup[key] = feat
    return lookup


def _derive(feat, feat_lookup):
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
        lookup_key = models.normalize_name(raw_text.rstrip('.'))
        required_feat = feat_lookup.get(lookup_key)

        if required_feat and lookup_key != models.normalize_name(feat.name):
            if lookup_key in seen_required_feats:
                continue

            seen_required_feats.add(lookup_key)
            feat_links.append(
                models.FeatPrerequisite(
                    feat=feat,
                    required_feat=required_feat,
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
            models.FeatRequirement(
                feat=feat,
                type=parsed.type,
                name=parsed.name,
                value=parsed.value,
                raw_text=parsed.raw_text,
                order=order,
            )
        )

    return feat_links, requirements


def validate_prerequisite_text(text):
    """Check derived field limits before accepting an Admin edit."""
    _derive(models.Feat(prerequisite=text), {})


def _reconcile(model, existing, desired, fields, dry_run):
    """Match equal rows one-to-one so even repeated clauses retain their IDs."""

    def key(row):
        return tuple(getattr(row, field) for field in fields)

    pending = defaultdict(list)
    for row in existing:
        pending[key(row)].append(row.pk)
    additions = []
    for row in desired:
        matches = pending.get(key(row))
        if matches:
            matches.pop()
        else:
            additions.append(row)
    obsolete = [pk for ids in pending.values() for pk in ids]
    if not dry_run:
        if obsolete:
            model.objects.filter(pk__in=obsolete).delete()
        if additions:
            model.objects.bulk_create(additions)
    return f'{model._meta.model_name}: added={len(additions)} removed={len(obsolete)}'


def _sync(feats, lookup, links, requirements, dry_run):
    desired_links = []
    desired_requirements = []
    for feat in feats:
        new_links, new_requirements = _derive(feat, lookup)
        desired_links.extend(new_links)
        desired_requirements.extend(new_requirements)
    link_report = _reconcile(
        models.FeatPrerequisite,
        links,
        desired_links,
        ('feat_id', 'required_feat_id', 'order', 'raw_text'),
        dry_run,
    )
    requirement_report = _reconcile(
        models.FeatRequirement,
        requirements,
        desired_requirements,
        ('feat_id', 'order', 'raw_text', 'type', 'name', 'value'),
        dry_run,
    )
    return f'{link_report}\n{requirement_report}'


@transaction.atomic
def sync_feat_prerequisites(
    feat: models.Feat, feat_lookup: dict[str, models.Feat] | None = None
) -> None:
    if feat_lookup is None:
        feat_lookup = catalog()
    _sync(
        [feat],
        feat_lookup,
        feat.feat_prerequisite_links.all(),
        feat.requirements.all(),
        False,
    )


def sync_catalog(lookup=None, *, dry_run=False):
    """Caller owns the transaction spanning the catalog and its derived rows."""
    if lookup is None:
        lookup = catalog()
    return _sync(
        lookup.values(),
        lookup,
        models.FeatPrerequisite.objects.all(),
        models.FeatRequirement.objects.all(),
        dry_run,
    )
