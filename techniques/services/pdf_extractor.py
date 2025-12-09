"""
PDF extraction service using docling.
"""

import os
from typing import Optional

from docling.document_converter import DocumentConverter


class PDFExtractor:
    """Service for extracting text from PDF files using docling."""

    def __init__(self):
        """Initialize the PDF extractor."""
        self.converter = DocumentConverter()

    def extract_pages(
        self,
        pdf_path: str,
        output_path: str,
        start_page: Optional[int] = None,
        end_page: Optional[int] = None,
    ) -> str:
        """
        Extract pages from PDF and save to markdown.

        Args:
            pdf_path: Path to PDF file
            output_path: Path to save extracted markdown
            start_page: Starting page number (optional)
            end_page: Ending page number (optional)

        Returns:
            Path to output file

        Raises:
            FileNotFoundError: If PDF file doesn't exist
        """
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f'PDF file not found at {pdf_path}')

        # Convert pages
        if start_page is not None and end_page is not None:
            print(f'Converting pages {start_page}-{end_page} of {pdf_path}...')
            try:
                result = self.converter.convert(
                    pdf_path, page_range=(start_page, end_page)
                )
            except TypeError as e:
                print(
                    f'Warning: page_range failed ({e}), '
                    f'trying page_numbers...'
                )
                result = self.converter.convert(
                    pdf_path,
                    page_numbers=list(range(start_page, end_page + 1)),
                )
        else:
            print(f'Converting entire PDF: {pdf_path}...')
            result = self.converter.convert(pdf_path)

        # Export to Markdown
        markdown_content = result.document.export_to_markdown()

        # Ensure output directory exists
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        # Save to file
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(markdown_content)

        print(f'Successfully saved extracted content to {output_path}')
        return output_path

    def extract_technique_type(
        self,
        pdf_path: str,
        technique_type: str,
        output_dir: str,
        page_ranges: dict[str, tuple[int, int]],
    ) -> str:
        """
        Extract specific technique type pages from PDF.

        Args:
            pdf_path: Path to PDF file
            technique_type: Type of technique (e.g., 'fuinjutsu')
            output_dir: Directory to save extracted markdown
            page_ranges: Dictionary mapping technique types to page ranges

        Returns:
            Path to output file

        Raises:
            ValueError: If technique type not in page_ranges
        """
        technique_type_lower = technique_type.lower()

        if technique_type_lower not in page_ranges:
            raise ValueError(
                f'Unknown technique type: {technique_type}. '
                f"Available types: {', '.join(page_ranges.keys())}"
            )

        start_page, end_page = page_ranges[technique_type_lower]
        output_filename = f'techniques_{technique_type_lower}_extracted.md'
        output_path = os.path.join(output_dir, output_filename)

        return self.extract_pages(pdf_path, output_path, start_page, end_page)
