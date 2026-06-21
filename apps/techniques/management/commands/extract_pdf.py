"""
Django management command to extract techniques from PDF using docling.
"""

import os

from django.core.management.base import BaseCommand, CommandError

from apps.core.services.pdf_extractor import PDFExtractor

# Page ranges for different technique types
TECHNIQUE_PAGE_RANGES = {
    'types_and_subtypes': (104, 105),
    'chakra_control': (113, 119),
    'fuinjutsu': (121, 127),
    'genjutsu': (129, 141),
    'ninjutsu': (149, 207),
    'taijutsu': (211, 232),
    'training': (234, 237),
    'special_styles_and_schools': (239, 250),
    'hijutsu_kinjutsu': (258, 265),
    'lost_hijutsu_kinjutsu': (265, 277),
    'people_org_hijutsu_kinjutsu': (277, 307),
    'clone_techniques': (307, 310),
    'clan_techniques': (313, 352),
}

FEAT_PAGE_RANGES = {
    'general_feats': (45, 47),
    'first_level_feats': (47, 48),
    'weaponry_feats': (48, 50),
    'technique_feats': (50, 53),
    'meta_chakra_feats': (53, 56),
    'class_based_feats': (57, 58),
    'item_creation_feats': (58, 59),
    'clan_feats': (312, 350),
}

# combine both dictionaries
GENERAL_PAGE_RANGES = {**TECHNIQUE_PAGE_RANGES, **FEAT_PAGE_RANGES}


class Command(BaseCommand):
    """Extract technique data from PDF using docling."""

    help = 'Extract technique data from NarutoD20 PDF to markdown'

    def add_arguments(self, parser):
        parser.add_argument(
            'pdf_path',
            type=str,
            nargs='?',
            default=os.environ.get(
                'NARUTOD20_PDF_PATH', 'data_sources/pdf/narutod20_redux.pdf'
            ),
            help='Path to PDF file (default: $NARUTOD20_PDF_PATH or data_sources/pdf/narutod20_redux.pdf)',
        )
        parser.add_argument(
            '--type',
            type=str,
            help=f'Extract specific technique type: {", ".join(GENERAL_PAGE_RANGES.keys())}',
        )
        parser.add_argument(
            '--pages',
            type=str,
            help='Page range to extract (format: START-END, e.g., 104-105)',
        )
        parser.add_argument(
            '--output',
            type=str,
            help='Output file path (default: data_sources/extracted/TYPE.md)',
        )
        parser.add_argument(
            '--all', action='store_true', help='Extract all technique types'
        )

    def handle(self, *args, **options):
        """Execute the command."""
        pdf_path = options['pdf_path']
        technique_type = options.get('type')
        pages = options.get('pages')
        output_path = options.get('output')
        extract_all = options.get('all', False)

        # Initialize extractor
        extractor = PDFExtractor()

        # Extract all types
        if extract_all:
            self.stdout.write(
                self.style.SUCCESS('Extracting all technique types...')
            )
            for tech_type in GENERAL_PAGE_RANGES.keys():
                if tech_type == 'types_and_subtypes':
                    continue
                try:
                    self._extract_type(extractor, pdf_path, tech_type)
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error extracting {tech_type}: {e}')
                    )
            return

        # Extract specific type
        if technique_type:
            self._extract_type(
                extractor, pdf_path, technique_type, output_path
            )
            return

        # Extract custom page range
        if pages:
            if not output_path:
                raise CommandError('--output is required when using --pages')

            try:
                start, end = map(int, pages.split('-'))
            except ValueError:
                raise CommandError(
                    'Invalid page range format. Use: START-END (e.g., 104-105)'
                )

            try:
                extractor.extract_pages(pdf_path, output_path, start, end)
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Extracted pages {start}-{end} to {output_path}'
                    )
                )
            except FileNotFoundError as e:
                raise CommandError(str(e))
            return

        # No options provided - show help
        self.stdout.write(
            self.style.WARNING('Please specify --type, --pages, or --all')
        )
        self.print_help('manage.py', 'extract_pdf')

    def _extract_type(
        self,
        extractor: PDFExtractor,
        pdf_path: str,
        technique_type: str,
        output_path: str = None,
    ):
        """
        Extract a specific technique type.

        Args:
            extractor: PDFExtractor instance
            pdf_path: Path to PDF file
            technique_type: Type of technique to extract
            output_path: Optional custom output path
        """
        if technique_type.lower() not in GENERAL_PAGE_RANGES:
            raise CommandError(
                f'Unknown technique type: {technique_type}. '
                f'Available types: {", ".join(GENERAL_PAGE_RANGES.keys())}'
            )

        # Use default output path if not provided
        if not output_path:
            # Determine subdirectory based on type
            if technique_type.lower() in FEAT_PAGE_RANGES:
                subdir = 'feats'
            else:
                subdir = 'techniques'

            output_dir = os.path.join('data_sources/extracted', subdir)
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(
                output_dir, f'{technique_type.lower()}.md'
            )

        try:
            extractor.extract_technique_type(
                pdf_path,
                technique_type,
                os.path.dirname(output_path),
                GENERAL_PAGE_RANGES,
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f'Extracted {technique_type} to {output_path}'
                )
            )
        except (FileNotFoundError, ValueError) as e:
            raise CommandError(str(e))
