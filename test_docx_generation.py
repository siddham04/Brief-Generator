"""
Quick test that DOCX generation uses the template and applies all requested changes.
Run from repo root: python test_docx_generation.py
Then open outputs/test_docx_check.docx and verify:
  - Layout matches Virgin Media O2 template (cover, TOC, then content)
  - No new page before each heading
  - No numbering (1., 2., 1.1) beside section headings
"""
import sys
import os
import asyncio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
from utils import write_md_to_word, _get_docx_template_path

SAMPLE_MD = """# Acme Corp (Test Company)

## Company Overview

Acme Corp is a sample company used for testing the report generator.

**Specialties**
- Software
- Consulting

**Year of Establishment**
2020

## Products and Services

We offer the following:

| Product | Description |
|---------|-------------|
| Product A | Description A |
| Product B | Description B |

## Summary

This is a test report to verify DOCX formatting.
"""

async def main():
    template_path = _get_docx_template_path()
    if template_path:
        print(f"Using template: {template_path}")
    else:
        print("No template found (will use default document).")
        print("  To use Virgin Media O2 template, place 'Virgin Media O2 (UK).docx' in Downloads or set DOCX_TEMPLATE_PATH.")

    os.makedirs("outputs", exist_ok=True)
    out = await write_md_to_word(SAMPLE_MD, "test_docx_check")
    if out:
        path = os.path.abspath("outputs/test_docx_check.docx")
        print(f"Created: {path}")
        print("Open this file and check: headings don't start new page, no section numbers.")
        return 0
    print("DOCX generation failed.")
    return 1

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
