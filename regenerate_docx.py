"""
Script to regenerate a DOCX file from an existing MD file.
Usage: python regenerate_docx.py <task_id>
Example: python regenerate_docx.py task_1770806323_9e2263a4b2
"""
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from utils import write_md_to_word

async def regenerate_docx(task_id: str):
    """Regenerate DOCX file from existing MD file."""
    md_path = f"outputs/{task_id}.md"
    docx_path = f"outputs/{task_id}.docx"
    
    if not os.path.exists(md_path):
        print(f"Error: MD file not found: {md_path}")
        return False
    
    print(f"Reading MD file: {md_path}")
    with open(md_path, 'r', encoding='utf-8') as f:
        md_content = f.read()
    
    print(f"Regenerating DOCX file: {docx_path}")
    result_path = await write_md_to_word(md_content, task_id)
    
    if result_path and os.path.exists(docx_path):
        print(f"Success! DOCX file created: {docx_path}")
        return True
    else:
        print(f"Error: Failed to create DOCX file")
        return False

if __name__ == "__main__":
    import asyncio
    
    if len(sys.argv) < 2:
        print("Usage: python regenerate_docx.py <task_id>")
        print("Example: python regenerate_docx.py task_1770806323_9e2263a4b2")
        sys.exit(1)
    
    task_id = sys.argv[1]
    # Remove .md extension if provided
    task_id = task_id.replace('.md', '')
    
    success = asyncio.run(regenerate_docx(task_id))
    sys.exit(0 if success else 1)
