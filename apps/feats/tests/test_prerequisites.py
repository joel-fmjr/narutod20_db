from django.test import TestCase

from apps.feats.models import Feat, FeatRequirement
from apps.feats.services.prerequisites import (
    parse_non_feat_requirement,
    split_prerequisite_text,
    sync_feat_prerequisites,
)


class FeatPrerequisiteParserTest(TestCase):
    def test_split_prerequisite_text_preserves_parenthesized_commas(self):
        self.assertEqual(
            split_prerequisite_text(
                'Craft (calligraphy, advanced) 4 ranks, Power Attack'
            ),
            ['Craft (calligraphy, advanced) 4 ranks', 'Power Attack'],
        )

    def test_parse_common_requirement_types(self):
        self.assertEqual(
            parse_non_feat_requirement('Str 13').type,
            FeatRequirement.RequirementType.ABILITY_SCORE,
        )
        self.assertEqual(
            parse_non_feat_requirement('base attack bonus +6').type,
            FeatRequirement.RequirementType.BASE_ATTACK_BONUS,
        )
        self.assertEqual(
            parse_non_feat_requirement('Chakra Control 4 ranks').type,
            FeatRequirement.RequirementType.SKILL_RANK,
        )
        self.assertEqual(
            parse_non_feat_requirement('Any item creation feat').type,
            FeatRequirement.RequirementType.FEAT_GROUP,
        )

    def test_sync_creates_feat_links_and_typed_requirements(self):
        required = Feat.objects.create(name='Power Attack')
        feat = Feat.objects.create(
            name='Cleave',
            prerequisite=(
                'Str 13, Power Attack, base attack bonus +1, '
                'Chakra Control 4 ranks'
            ),
        )

        sync_feat_prerequisites(feat)

        self.assertEqual(list(feat.prerequisite_feats.all()), [required])
        self.assertEqual(
            list(feat.requirements.values_list('type', 'name', 'value')),
            [
                ('ability_score', 'Strength', 13),
                ('base_attack_bonus', 'Base attack bonus', 1),
                ('skill_rank', 'Chakra Control', 4),
            ],
        )

    def test_sync_rebuilds_existing_rows(self):
        old_required = Feat.objects.create(name='Power Attack')
        new_required = Feat.objects.create(name='Combat Expertise')
        feat = Feat.objects.create(
            name='Improved Trip',
            prerequisite='Power Attack',
        )

        sync_feat_prerequisites(feat)
        feat.prerequisite = 'Combat Expertise, Int 13'
        feat.save()
        sync_feat_prerequisites(feat)

        self.assertNotIn(old_required, feat.prerequisite_feats.all())
        self.assertEqual(list(feat.prerequisite_feats.all()), [new_required])
        self.assertEqual(feat.requirements.count(), 1)
        self.assertEqual(feat.requirements.get().name, 'Intelligence')
