from docling.document_converter import DocumentConverter
import os

INITIAL_PAGE = 104
FINAL_PAGE = 105

def main():
    # Define paths
    base_dir = os.path.dirname(os.path.abspath(__file__))
    pdf_path = os.path.join(base_dir, "NarutoD20_redux.pdf")
    output_path = os.path.join(base_dir, "techniques_types_and_subtypes.md")

    if not os.path.exists(pdf_path):
        print(f"Error: PDF file not found at {pdf_path}")
        return

    print(f"Converting pages {INITIAL_PAGE}-{FINAL_PAGE} of {pdf_path}...")

    # Initialize converter
    converter = DocumentConverter()

    # Convert specific pages
    # Using the user's suggested parameter
    try:
        result = converter.convert(pdf_path, page_range=(INITIAL_PAGE, FINAL_PAGE))
    except TypeError as e:
        print(f"Warning: page_range failed ({e}), trying page_numbers...")
        # Fallback to page_numbers which takes a list of integers
        # range(211, 233) gives 211, ..., 232
        result = converter.convert(pdf_path, page_numbers=list(range(INITIAL_PAGE, FINAL_PAGE + 1)))

    # Export to Markdown
    markdown_content = result.document.export_to_markdown()

    # Save to file
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(markdown_content)

    print(f"Successfully saved extracted content to {output_path}")

if __name__ == "__main__":
    main()
