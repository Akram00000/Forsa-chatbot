#!/usr/bin/env python3
"""
Utility script to convert text content (from Gemini) to PDF format.
Usage: python generate_pdf_from_text.py input.txt output.pdf
"""

import sys
from pathlib import Path

try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
    from reportlab.lib.units import inch
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
except ImportError:
    print("❌ reportlab is not installed. Install it with:")
    print("   pip install reportlab")
    sys.exit(1)


def text_to_pdf(input_file: str, output_file: str):
    """Convert text file to PDF, handling page markers."""
    input_path = Path(input_file)
    if not input_path.exists():
        print(f"❌ Input file not found: {input_file}")
        sys.exit(1)
    
    text_content = input_path.read_text(encoding='utf-8')
    
    # Create PDF document
    doc = SimpleDocTemplate(
        output_file,
        pagesize=A4,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=72
    )
    
    # Container for the 'Flowable' objects
    story = []
    styles = getSampleStyleSheet()
    
    # Process lines
    lines = text_content.split('\n')
    current_page = 1
    
    for line in lines:
        line = line.strip()
        
        # Handle page markers
        if line.startswith('--- Page') or line.startswith('=== DOCUMENT'):
            if line.startswith('--- Page'):
                # Extract page number if needed
                try:
                    page_num = int(line.split('Page')[1].split('---')[0].strip())
                    if page_num > current_page:
                        story.append(PageBreak())
                        current_page = page_num
                except:
                    pass
            continue
        
        # Skip empty lines at start
        if not line and not story:
            continue
        
        # Add paragraph
        if line:
            # Preserve some formatting
            para = Paragraph(line.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'), 
                           styles['Normal'])
            story.append(para)
        else:
            story.append(Spacer(1, 0.2*inch))
    
    # Build PDF
    doc.build(story)
    print(f"✅ PDF generated: {output_file}")


def main():
    if len(sys.argv) < 3:
        print("Usage: python generate_pdf_from_text.py <input.txt> <output.pdf>")
        print("\nExample:")
        print("  python generate_pdf_from_text.py gemini_output.txt offre_commerciale.pdf")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[2]
    
    text_to_pdf(input_file, output_file)


if __name__ == "__main__":
    main()

