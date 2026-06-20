"""
Tests for the backfill_pages page-map builder.

The builder maps a technique's normalized name to the source-book page where it
is *actually defined* (a name line backed by a ``Rank:`` stat block), ignoring
index tables and prose citations. These tests exercise that logic directly
against small inline markdown fixtures — no database required.
"""

from django.test import SimpleTestCase

from apps.techniques.management.commands.backfill_pages import (
    build_page_map,
    normalize,
)

# A compact fixture mirroring the real chapter structure: page markers, heading
# definitions, an index table, a prose citation, a "See X" stub that is
# superseded by a later real definition, a stub-only technique, a one-line
# OCR-mangled definition, and an English-only heading without parentheses.
FIXTURE = """\
<!-- page: 113 -->

#### AKARI (TRUE LIGHT)

Chakra Control (Spirit)

Rank: 3 (C); Learn DC: 15, 2 successes; Perform: 4 (DC 16); Cost: 1

You cause a touched object to shine like a torch.

<!-- page: 114 -->

CHAKRA UTSUSHI NO JUTSU (CHAKRA REVEALING TECHNIQUE) Chakra Control

Rank: 3 (B); Learn DC: 17, 3 successes; Perform: 5 (DC 18); Cost: 2

The Chakra Threads animating the target light up.

<!-- page: 120 -->

| RANK 4   | Goukakyuu no Jutsu (Grand Fireball Technique)   |   161 |
|          | Akari (True Light)                              |   113 |

<!-- page: 161 -->

#### GOUKAKYUU NO JUTSU (GRAND FIREBALL TECHNIQUE)

Ninjutsu (Katon) [Fire]

Rank: 4 (C); Learn DC: 16, 2 successes; Perform: 4 (DC 16); Cost: 4

A great fireball. See Akari (True Light), p113, for the light it sheds.

<!-- page: 194 -->

#### SHINKUUDAN NO JUTSU (AIR VOID BURST TECHNIQUE)

See Godai Ransatsu: Shodan Jutsu (p159).

<!-- page: 234 -->

#### CRAFT GREATER CHAKRA STORING GEM

You become able to craft Greater Chakra Storing Gems.

<!-- page: 282 -->

#### ISHI BUNSHIN NO JUTSU (STONE REPLICATION TECHNIQUE)

See Clone Techniques, p307.

<!-- page: 308 -->

#### ISHI BUNSHIN NO JUTSU (STONE REPLICATION TECHNIQUE)

Ninjutsu (Doton) [Earth] Rank: 6 (B); Learn DC: 20, 5 successes; Cost: 10

This forbidden technique creates a single earth clone.
"""


class NormalizeTest(SimpleTestCase):
    def test_strips_non_alphanumeric_and_uppercases(self):
        self.assertEqual(normalize('Jou no In: Kai'), 'JOUNOINKAI')

    def test_robust_to_ocr_spacing_and_dashes(self):
        self.assertEqual(
            normalize('KUMONOSU ROKEN NO J UTSU'), 'KUMONOSUROKENNOJUTSU'
        )


class BuildPageMapTest(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.page_map = build_page_map(FIXTURE)

    def page_of(self, name):
        return self.page_map.get(normalize(name))

    def test_standard_heading_definition(self):
        self.assertEqual(self.page_of('AKARI'), 113)

    def test_mangled_one_line_definition(self):
        # No "####" heading; name + type on one line, Rank on the next.
        self.assertEqual(self.page_of('CHAKRA UTSUSHI NO JUTSU'), 114)

    def test_index_table_row_is_ignored(self):
        # Goukakyuu is listed in the page-120 index table but defined on 161.
        self.assertEqual(self.page_of('GOUKAKYUU NO JUTSU'), 161)

    def test_prose_citation_does_not_move_page(self):
        # "See Akari (True Light), p113" appears on page 161; Akari stays 113.
        self.assertEqual(self.page_of('AKARI'), 113)

    def test_stub_only_keeps_its_own_entry_page(self):
        # Shinkuudan only ever appears as its own "See Godai Ransatsu" stub.
        self.assertEqual(self.page_of('SHINKUUDAN NO JUTSU'), 194)

    def test_english_only_heading_without_parens(self):
        self.assertEqual(
            self.page_of('CRAFT GREATER CHAKRA STORING GEM'), 234
        )

    def test_real_definition_beats_earlier_see_x_stub(self):
        # Ishi Bunshin: "See Clone Techniques" stub at 282, real def at 308.
        self.assertEqual(self.page_of('ISHI BUNSHIN NO JUTSU'), 308)


class BuildPageMapChapterOrderTest(SimpleTestCase):
    def test_earlier_chapter_wins_for_duplicate_key(self):
        ch9 = '<!-- page: 100 -->\n\n#### FOO NO JUTSU (BAR)\n\nNinjutsu\n\nRank: 1 (E); Learn DC: 1\n'
        ch10 = '<!-- page: 300 -->\n\n#### FOO NO JUTSU (BAR)\n\nNinjutsu\n\nRank: 1 (E); Learn DC: 1\n'
        page_map = build_page_map(ch9, ch10)
        self.assertEqual(page_map[normalize('FOO NO JUTSU')], 100)
