import aiofiles
import urllib
import uuid
import mistune
import os
import re

async def write_to_file(filename: str, text: str) -> None:
    """Asynchronously write text to a file in UTF-8 encoding.

    Args:
        filename (str): The filename to write to.
        text (str): The text to write.
    """
    # Ensure text is a string
    if not isinstance(text, str):
        text = str(text)

    # Convert text to UTF-8, replacing any problematic characters
    text_utf8 = text.encode('utf-8', errors='replace').decode('utf-8')

    async with aiofiles.open(filename, "w", encoding='utf-8') as file:
        await file.write(text_utf8)

async def write_text_to_md(text: str, path: str) -> str:
    """Writes text to a Markdown file and returns the file path.

    Args:
        text (str): Text to write to the Markdown file.

    Returns:
        str: The file path of the generated Markdown file.
    """
    task = uuid.uuid4().hex
    file_path = f"{path}/{task}.md"
    await write_to_file(file_path, text)
    print(f"Report written to {file_path}")
    return file_path


async def write_md_to_pdf(text: str, path: str) -> str:
    """Converts Markdown text to a PDF file and returns the file path.

    Args:
        text (str): Markdown text to convert.

    Returns:
        str: The encoded file path of the generated PDF.
    """
    task = uuid.uuid4().hex
    file_path = f"{path}/{task}.pdf"

    try:
        # Get the directory of the current file
        current_dir = os.path.dirname(os.path.abspath(__file__))
        css_path = os.path.join(current_dir, "pdf_styles.css")
        
        # Moved imports to inner function to avoid known import errors with gobject-2.0
        from md2pdf.core import md2pdf
        md2pdf(file_path,
               md_content=text,
               css_file_path=css_path,
               base_url=None)
        print(f"Report written to {file_path}")
    except Exception as e:
        print(f"Error in converting Markdown to PDF: {e}")
        return ""

    encoded_file_path = urllib.parse.quote(file_path)
    return encoded_file_path


def _parse_markdown_table(table_text: str):
    """Parse a markdown table into headers and rows."""
    lines = [line.strip() for line in table_text.strip().split('\n') if line.strip()]
    if len(lines) < 2:
        return None
    header_line = lines[0]
    if not header_line.startswith('|') or not header_line.endswith('|'):
        return None
    headers = [cell.strip() for cell in header_line.strip('|').split('|')]
    separator = lines[1]
    if not re.match(r'^[\|\s\-:]+$', separator):
        return None
    rows = []
    for line in lines[2:]:
        if line.startswith('|') and line.endswith('|'):
            cells = [cell.strip() for cell in line.strip('|').split('|')]
            while len(cells) < len(headers):
                cells.append('')
            cells = cells[:len(headers)]
            rows.append(cells)
    return headers, rows


def _add_table_to_doc(doc, headers, rows):
    """Add a properly formatted table to a Word document."""
    from docx.shared import Pt, RGBColor
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn, nsdecls
    from docx.oxml import parse_xml

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    header_row = table.rows[0]
    for i, header_text in enumerate(headers):
        cell = header_row.cells[i]
        cell.text = ''
        paragraph = cell.paragraphs[0]
        run = paragraph.add_run(header_text)
        run.bold = True
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(255, 255, 255)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="2F5496" w:val="clear"/>')
        cell._tc.get_or_add_tcPr().append(shading)

    for row_idx, row_data in enumerate(rows):
        row = table.rows[row_idx + 1]
        for col_idx, cell_text in enumerate(row_data):
            cell = row.cells[col_idx]
            cell.text = ''
            paragraph = cell.paragraphs[0]
            run = paragraph.add_run(cell_text)
            run.font.size = Pt(9)
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            if row_idx % 2 == 0:
                shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="D6E4F0" w:val="clear"/>')
                cell._tc.get_or_add_tcPr().append(shading)

    table.autofit = True
    doc.add_paragraph('')


def _get_docx_template_path():
    """Return path to the company profile DOCX template (RSI Panasonic or Virgin Media O2)."""
    path = os.environ.get("DOCX_TEMPLATE_PATH", "").strip()
    if path and os.path.isfile(path):
        return path
    current_dir = os.path.dirname(os.path.abspath(__file__))
    backend_assets = os.path.join(current_dir, "..", "..", "..", "backend", "assets")
    for name in (
        "Company_Profile_Template.docx",
        "RSI_Company_Profile_Panasonic_Connect.docx",
        "Virgin_Media_O2_UK.docx",
    ):
        candidate = os.path.join(backend_assets, name)
        if os.path.isfile(candidate):
            return candidate
    try:
        downloads = os.path.join(os.path.expanduser("~"), "Downloads")
        for name in ("RSI_Company_Profile_Panasonic Connect.docx", "Virgin Media O2 (UK).docx"):
            fallback = os.path.join(downloads, name)
            if os.path.isfile(fallback):
                return fallback
    except Exception:
        pass
    return ""


def _get_paragraph_text_from_element(p_element):
    """Get plain text from a w:p XML element."""
    from docx.oxml.ns import qn
    parts = []
    for t in p_element.findall(qn("w:r")):
        for wt in t.findall(qn("w:t")):
            if wt.text:
                parts.append(wt.text)
    return "".join(parts)


def _clear_body_from_first_heading1(doc):
    """Remove body from first Heading 1 or first 'About ' paragraph (Panasonic template)."""
    from docx.oxml.ns import qn
    body = doc.element.body
    children = list(body)
    start_index = None
    for idx, child in enumerate(children):
        if child.tag != qn("w:p"):
            continue
        pPr = child.find(qn("w:pPr"))
        pStyle = None
        if pPr is not None:
            style_el = pPr.find(qn("w:pStyle"))
            if style_el is not None:
                pStyle = style_el.get(qn("w:val"))
        if pStyle in ("Heading 1", "Heading1"):
            start_index = idx
            break
    if start_index is None:
        for idx, child in enumerate(children):
            if child.tag != qn("w:p"):
                continue
            text = _get_paragraph_text_from_element(child).strip()
            if text.startswith("About "):
                start_index = idx
                break
    if start_index is not None:
        _qn = qn
        last_idx = len(children) - 1
        for i in range(last_idx, start_index - 1, -1):
            if i == last_idx and children[i].tag == _qn("w:sectPr"):
                continue
            body.remove(children[i])


def _replace_document_title(doc, new_title: str):
    """Replace template company name(s) with new title. Handles Panasonic and Virgin Media O2."""
    if not new_title or not new_title.strip():
        return
    title = new_title.strip()
    old_phrases = [
        "Panasonic Connect North America",
        "Virgin Media O2",
        "Panasonic Connect",
    ]
    for old_phrase in old_phrases:
        for p in doc.paragraphs:
            if old_phrase in p.text:
                for run in p.runs:
                    if old_phrase in run.text:
                        run.text = run.text.replace(old_phrase, title)
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        if old_phrase in p.text:
                            for run in p.runs:
                                if old_phrase in run.text:
                                    run.text = run.text.replace(old_phrase, title)


def _extract_report_title_from_markdown(text: str):
    """Extract first H1 heading from markdown for report title."""
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("# "):
            return s[2:].strip()
        if s.startswith("#"):
            t = s.lstrip("#").strip()
            if t:
                return t
    return ""


def _build_executive_summary_and_takeaways(text: str):
    """Build an extended executive summary and key takeaways from markdown report text."""
    excluded_headings = {
        "table of contents",
        "executive summary",
        "references",
        "sources",
        "bibliography",
        "appendix",
        "conclusion",
    }
    headings = []
    prose_lines = []
    in_reference_block = False

    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            continue

        if stripped.startswith("#"):
            heading = stripped.lstrip("#").strip()
            heading_lower = heading.lower()
            if heading_lower in {"references", "sources", "bibliography", "appendix"}:
                in_reference_block = True
            elif heading_lower not in excluded_headings:
                headings.append(heading)
            continue

        if in_reference_block:
            continue
        if stripped.startswith("|") or re.match(r"^[:\-\|\s]+$", stripped):
            continue

        if re.match(r"^(\-|\*|\d+\.)\s+", stripped):
            stripped = re.sub(r"^(\-|\*|\d+\.)\s+", "", stripped).strip()
        prose_lines.append(stripped)

    prose = " ".join(prose_lines)
    prose = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", prose)
    prose = re.sub(r"[*_`#>]+", "", prose)
    prose = re.sub(r"\s+", " ", prose).strip()

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", prose) if len(s.strip()) > 30]
    summary_sentences = []
    current_words = 0
    target_min_words = 320
    target_max_words = 430

    for sentence in sentences:
        sentence_words = len(sentence.split())
        if current_words + sentence_words > target_max_words:
            break
        summary_sentences.append(sentence)
        current_words += sentence_words
        if current_words >= target_min_words:
            break

    if current_words < 220:
        if headings:
            section_preview = ", ".join(headings[:8])
            summary_sentences.append(
                f"The report examines the topic through core sections including {section_preview}, "
                "integrating research findings, comparisons, and practical implications."
            )
        summary_sentences.append(
            "Overall, the analysis highlights the most important developments, risks, opportunities, "
            "and recommended priorities that can support informed decision-making."
        )
        summary_sentences.append(
            "It also consolidates the broader strategic context, outlining how current trends are likely "
            "to influence outcomes, what assumptions are most credible, and where focused execution can "
            "deliver the strongest impact."
        )

    summary_text = " ".join(summary_sentences).strip()
    if not summary_text:
        summary_text = (
            "This executive summary presents the core findings of the report, synthesizing the major "
            "themes, evidence, and implications into a concise overview for quick decision-making."
        )

    takeaway_min = 5
    takeaway_max = 7
    insight_keywords = (
        "insight", "finding", "conclusion", "recommend", "priority", "risk",
        "opportunit", "impact", "trend", "challenge", "strength", "weakness",
        "growth", "decline", "increase", "decrease", "critical", "key",
    )

    def _score_sentence(sentence: str) -> int:
        lower = sentence.lower()
        score = 0
        score += sum(2 for k in insight_keywords if k in lower)
        if re.search(r"\d", sentence):
            score += 2
        words = len(sentence.split())
        if 10 <= words <= 36:
            score += 2
        if lower.startswith(("therefore", "overall", "in summary", "as a result")):
            score += 2
        return score

    ranked_sentences = sorted(
        ((idx, s, _score_sentence(s)) for idx, s in enumerate(sentences)),
        key=lambda item: (-item[2], item[0]),
    )

    takeaways = []
    for _, sentence, score in ranked_sentences:
        if len(takeaways) >= takeaway_max:
            break
        if score <= 0:
            continue
        simplified = re.sub(r"\s+", " ", sentence).strip()
        if len(simplified.split()) > 28:
            simplified = " ".join(simplified.split()[:28]).rstrip(",.;:") + "."
        if simplified and simplified not in takeaways:
            takeaways.append(simplified)

    if len(takeaways) < takeaway_min:
        for sentence in sentences:
            if len(takeaways) >= takeaway_max:
                break
            simplified = re.sub(r"\s+", " ", sentence).strip()
            if len(simplified.split()) > 24:
                simplified = " ".join(simplified.split()[:24]).rstrip(",.;:") + "."
            if simplified and simplified not in takeaways:
                takeaways.append(simplified)

    if len(takeaways) < takeaway_min:
        takeaways = [
            "The report synthesizes findings into practical themes.",
            "Key evidence is compared to surface major trends and implications.",
            "Risks and opportunities are identified to support planning.",
            "Recommendations are presented to guide next actions.",
            "Priority areas are clearly highlighted for faster decision-making.",
            "Dependencies and constraints are outlined to reduce execution risk.",
            "Key assumptions are made explicit to improve transparency.",
            "Immediate and mid-term actions are distinguished for implementation clarity.",
        ][:takeaway_max]

    return summary_text, takeaways[:takeaway_max]


def _add_executive_summary_page(doc, text: str):
    """Add an executive summary page before the table of contents."""
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK

    summary_text, takeaways = _build_executive_summary_and_takeaways(text)

    title_para = doc.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_para.paragraph_format.space_before = Pt(12)
    title_para.paragraph_format.space_after = Pt(10)
    title_run = title_para.add_run("Executive Summary")
    title_run.bold = True
    title_run.font.size = Pt(16)
    title_run.font.name = "Calibri"
    title_run.font.color.rgb = RGBColor(46, 116, 181)

    summary_para = doc.add_paragraph()
    summary_para.paragraph_format.space_after = Pt(10)
    summary_para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    summary_run = summary_para.add_run(summary_text)
    summary_run.font.name = "Calibri"
    summary_run.font.size = Pt(11)

    key_title_para = doc.add_paragraph()
    key_title_para.paragraph_format.space_before = Pt(4)
    key_title_para.paragraph_format.space_after = Pt(4)
    key_title_run = key_title_para.add_run("Key Takeaways")
    key_title_run.bold = True
    key_title_run.font.name = "Calibri"
    key_title_run.font.size = Pt(12)
    key_title_run.font.color.rgb = RGBColor(46, 116, 181)

    for takeaway in takeaways[:7]:
        bullet_para = doc.add_paragraph()
        used_bullet_style = False
        try:
            bullet_para.style = "List Bullet"
            used_bullet_style = True
        except KeyError:
            try:
                bullet_para.style = "List Paragraph"
            except KeyError:
                pass
        bullet_para.paragraph_format.space_before = Pt(1)
        bullet_para.paragraph_format.space_after = Pt(1)
        bullet_text = takeaway if used_bullet_style else f"- {takeaway}"
        bullet_run = bullet_para.add_run(bullet_text)
        bullet_run.font.name = "Calibri"
        bullet_run.font.size = Pt(10)

    page_break_para = doc.add_paragraph()
    page_break_para.add_run().add_break(WD_BREAK.PAGE)


def _insert_executive_summary_before_toc(doc, text: str):
    """Insert executive summary page before an existing TOC in template documents."""
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK

    toc_para = None
    for para in doc.paragraphs:
        if para.text.strip().lower() == "table of contents":
            toc_para = para
            break

    if toc_para is None:
        _add_executive_summary_page(doc, text)
        return

    summary_text, takeaways = _build_executive_summary_and_takeaways(text)

    title_para = toc_para.insert_paragraph_before()
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_para.paragraph_format.space_before = Pt(12)
    title_para.paragraph_format.space_after = Pt(10)
    title_run = title_para.add_run("Executive Summary")
    title_run.bold = True
    title_run.font.size = Pt(16)
    title_run.font.name = "Calibri"
    title_run.font.color.rgb = RGBColor(46, 116, 181)

    summary_para = toc_para.insert_paragraph_before(summary_text)
    summary_para.paragraph_format.space_after = Pt(10)
    summary_para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for run in summary_para.runs:
        run.font.name = "Calibri"
        run.font.size = Pt(11)

    key_title_para = toc_para.insert_paragraph_before()
    key_title_para.paragraph_format.space_before = Pt(4)
    key_title_para.paragraph_format.space_after = Pt(4)
    key_title_run = key_title_para.add_run("Key Takeaways")
    key_title_run.bold = True
    key_title_run.font.name = "Calibri"
    key_title_run.font.size = Pt(12)
    key_title_run.font.color.rgb = RGBColor(46, 116, 181)

    for takeaway in takeaways[:7]:
        bullet_para = toc_para.insert_paragraph_before()
        used_bullet_style = False
        try:
            bullet_para.style = "List Bullet"
            used_bullet_style = True
        except KeyError:
            try:
                bullet_para.style = "List Paragraph"
            except KeyError:
                pass
        bullet_para.paragraph_format.space_before = Pt(1)
        bullet_para.paragraph_format.space_after = Pt(1)
        bullet_text = takeaway if used_bullet_style else f"- {takeaway}"
        bullet_run = bullet_para.add_run(bullet_text)
        bullet_run.font.name = "Calibri"
        bullet_run.font.size = Pt(10)

    break_para = toc_para.insert_paragraph_before()
    break_para.add_run().add_break(WD_BREAK.PAGE)


def _strip_heading_styles_from_template(doc):
    """Remove numbering, page-break-before from Heading styles AND disconnect
    the numbering definition's pStyle links so headings never get auto-numbered.
    """
    from docx.oxml.ns import qn
    for style_name in ['Heading 1', 'Heading 2', 'Heading 3', 'Heading 4']:
        try:
            style = doc.styles[style_name]
            pPr = style.element.find(qn('w:pPr'))
            if pPr is not None:
                numPr = pPr.find(qn('w:numPr'))
                if numPr is not None:
                    pPr.remove(numPr)
                pbBefore = pPr.find(qn('w:pageBreakBefore'))
                if pbBefore is not None:
                    pPr.remove(pbBefore)
        except KeyError:
            pass
    try:
        numbering_part = doc.part.numbering_part
        numbering_elem = numbering_part.element
        for absNum in numbering_elem.findall(qn('w:abstractNum')):
            for lvl in absNum.findall(qn('w:lvl')):
                pStyle = lvl.find(qn('w:pStyle'))
                if pStyle is not None:
                    val = pStyle.get(qn('w:val'))
                    if val and 'heading' in val.lower():
                        lvl.remove(pStyle)
    except Exception:
        pass


def _add_markdown_content_to_doc(doc, text: str, use_template_styles: bool = False):
    """Convert markdown text to a Word document with proper formatting.
    
    ALWAYS uses Normal paragraphs styled to look like headings (bold, blue, sized).
    Never uses Heading 1/2/3 styles because the template's numbering definitions
    auto-apply decimal numbering and page-break-before to Heading-styled paragraphs.
    """
    from docx.shared import Pt, RGBColor

    lines = text.split('\n')
    i = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped.startswith('|') and i + 1 < len(lines):
            table_lines = []
            j = i
            while j < len(lines) and lines[j].strip().startswith('|'):
                table_lines.append(lines[j])
                j += 1
            table_text = '\n'.join(table_lines)
            parsed = _parse_markdown_table(table_text)
            if parsed:
                headers, rows = parsed
                _add_table_to_doc(doc, headers, rows)
                i = j
                continue
            else:
                i += 1
                continue

        if stripped.startswith('#'):
            level = 0
            heading_text = stripped
            while heading_text.startswith('#'):
                level += 1
                heading_text = heading_text[1:]
            heading_text = heading_text.strip()
            if not heading_text:
                i += 1
                continue
            para = doc.add_paragraph(style='Normal')
            para.paragraph_format.page_break_before = False
            para.paragraph_format.keep_with_next = False
            if level == 1:
                para.paragraph_format.space_before = Pt(18)
                para.paragraph_format.space_after = Pt(6)
            elif level == 2:
                para.paragraph_format.space_before = Pt(12)
                para.paragraph_format.space_after = Pt(4)
            else:
                para.paragraph_format.space_before = Pt(8)
                para.paragraph_format.space_after = Pt(3)
            run = para.add_run(heading_text)
            run.font.name = 'Calibri'
            run.font.color.rgb = RGBColor(46, 116, 181)
            run.bold = True
            # Match RSI Panasonic Connect: 14pt main sections, 12pt subsections
            if level == 1:
                run.font.size = Pt(14)
            elif level == 2:
                run.font.size = Pt(12)
            elif level == 3:
                run.font.size = Pt(11)
            else:
                run.font.size = Pt(10)
            i += 1
            continue

        if stripped.startswith('- ') or stripped.startswith('* '):
            bullet_text = stripped[2:].strip()
            list_style = 'List Paragraph' if use_template_styles else 'List Bullet'
            try:
                paragraph = doc.add_paragraph(style=list_style)
            except KeyError:
                paragraph = doc.add_paragraph(style='List Bullet')
            _add_formatted_runs(paragraph, bullet_text)
            i += 1
            continue

        if re.match(r'^\d+\.\s', stripped):
            list_text = re.sub(r'^\d+\.\s', '', stripped).strip()
            list_style = 'List Paragraph' if use_template_styles else 'List Number'
            try:
                paragraph = doc.add_paragraph(style=list_style)
            except KeyError:
                paragraph = doc.add_paragraph(style='List Number')
            _add_formatted_runs(paragraph, list_text)
            i += 1
            continue

        para_lines = []
        while i < len(lines):
            current = lines[i].strip()
            if (not current or current.startswith('#') or current.startswith('|') or
                current.startswith('- ') or current.startswith('* ') or
                re.match(r'^\d+\.\s', current) or current.startswith('===')):
                break
            para_lines.append(current)
            i += 1

        if para_lines:
            full_text = ' '.join(para_lines)
            if full_text.strip().startswith('==='):
                continue
            paragraph = doc.add_paragraph()
            _add_formatted_runs(paragraph, full_text)
            continue

        i += 1


def _add_formatted_runs(paragraph, text: str):
    """Add text to a paragraph with bold and italic formatting from markdown."""
    from docx.shared import Pt

    pattern = r'(\*\*(.+?)\*\*|\*(.+?)\*|\[([^\]]+)\]\(([^)]+)\)|([^*\[]+))'

    last_end = 0
    for match in re.finditer(pattern, text):
        start = match.start()
        if start > last_end:
            run = paragraph.add_run(text[last_end:start])
            run.font.size = Pt(10)
        last_end = match.end()

        if match.group(2):
            run = paragraph.add_run(match.group(2))
            run.bold = True
            run.font.size = Pt(10)
        elif match.group(3):
            run = paragraph.add_run(match.group(3))
            run.italic = True
            run.font.size = Pt(10)
        elif match.group(4) and match.group(5):
            run = paragraph.add_run(match.group(4))
            run.font.size = Pt(10)
            run.font.underline = True
        elif match.group(6):
            run = paragraph.add_run(match.group(6))
            run.font.size = Pt(10)

    if last_end < len(text):
        run = paragraph.add_run(text[last_end:])
        run.font.size = Pt(10)


def _add_header_and_footer(doc):
    """Add header and footer images to all sections of the document.
    
    Adds:
    - Header image on the left side
    - R Systems logo on the top right of header
    - Footer image at the bottom
    
    Args:
        doc: The python-docx Document object.
    """
    from docx.shared import Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    
    # Get the directory where this file is located, then go up to find backend/assets
    current_dir = os.path.dirname(os.path.abspath(__file__))
    # Navigate to backend/assets/images from multi_agents/agents/utils/
    backend_dir = os.path.join(current_dir, "..", "..", "..", "backend")
    header_path = os.path.join(backend_dir, "assets", "images", "header.png")
    footer_path = os.path.join(backend_dir, "assets", "images", "footer.png")
    logo_path = os.path.join(backend_dir, "assets", "images", "logo.png")
    
    # Check if images exist, if not, skip header/footer setup
    missing_images = []
    if not os.path.exists(header_path):
        missing_images.append(f"Header: {header_path}")
    if not os.path.exists(footer_path):
        missing_images.append(f"Footer: {footer_path}")
    if not os.path.exists(logo_path):
        missing_images.append(f"Logo: {logo_path}")
    
    if missing_images:
        print("=" * 70)
        print("WARNING: Header/footer images not found!")
        print("=" * 70)
        for img in missing_images:
            print(f"  Missing: {img}")
        print(f"\nPlease place the images in: {os.path.dirname(header_path)}")
        print("Required files:")
        print("  - header.png (header image)")
        print("  - footer.png (footer image)")
        print("  - logo.png (R Systems logo)")
        print("=" * 70)
        print("Skipping header/footer setup. Reports will be generated without headers/footers.")
        return
    
    print(f"✓ Found all header/footer images:")
    print(f"  Header: {header_path}")
    print(f"  Footer: {footer_path}")
    print(f"  Logo: {logo_path}")
    
    for section in doc.sections:
        try:
            # Set up header
            header = section.header
            
            # Clear existing header content
            if len(header.paragraphs) > 0:
                header.paragraphs[0].clear()
            else:
                header.add_paragraph()
            
            # Remove any existing tables
            for table in header.tables:
                header._element.remove(table._element)
            
            # Create a table in header to position header image and logo
            header_table = header.add_table(rows=1, cols=2)
            header_table.columns[0].width = Inches(6.5)
            header_table.columns[1].width = Inches(1.5)
            
            # Left cell: header image
            left_cell = header_table.rows[0].cells[0]
            left_cell.paragraphs[0].clear()
            left_cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
            left_run = left_cell.paragraphs[0].add_run()
            left_run.add_picture(header_path, width=Inches(6.5))
            
            # Right cell: logo
            right_cell = header_table.rows[0].cells[1]
            right_cell.paragraphs[0].clear()
            right_cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
            right_run = right_cell.paragraphs[0].add_run()
            right_run.add_picture(logo_path, width=Inches(1.2))  # Logo size
            
            # Set up footer
            footer = section.footer
            
            # Clear existing footer content
            if len(footer.paragraphs) > 0:
                footer.paragraphs[0].clear()
            else:
                footer.add_paragraph()
            
            # Add footer image
            footer_para = footer.paragraphs[0]
            footer_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run_footer = footer_para.add_run()
            run_footer.add_picture(footer_path, width=Inches(8.27))  # Full page width
            
            print(f"✓ Header and footer added successfully to section")
            
        except Exception as e:
            print(f"ERROR adding header/footer to section: {e}")
            import traceback
            traceback.print_exc()


def _add_table_of_contents(doc, text: str):
    """Add a Table of Contents page at the beginning of the document."""
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn, nsdecls
    from docx.oxml import parse_xml, OxmlElement

    # Add TOC title - centered and larger font
    toc_title_para = doc.add_paragraph()
    toc_title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_title_para.paragraph_format.space_before = Pt(12)
    toc_title_para.paragraph_format.space_after = Pt(12)
    toc_title_run = toc_title_para.add_run('Table of Contents')
    toc_title_run.bold = True
    toc_title_run.font.size = Pt(16)
    toc_title_run.font.name = 'Calibri'
    toc_title_run.font.color.rgb = RGBColor(46, 116, 181)  # Blue from sample document

    paragraph = doc.add_paragraph()
    run = paragraph.add_run()
    fldChar_begin = OxmlElement('w:fldChar')
    fldChar_begin.set(qn('w:fldCharType'), 'begin')
    run._r.append(fldChar_begin)

    run2 = paragraph.add_run()
    instrText = OxmlElement('w:instrText')
    instrText.set(qn('xml:space'), 'preserve')
    instrText.text = ' TOC \\o "1-3" \\h \\z \\u '
    run2._r.append(instrText)

    run3 = paragraph.add_run()
    fldChar_separate = OxmlElement('w:fldChar')
    fldChar_separate.set(qn('w:fldCharType'), 'separate')
    run3._r.append(fldChar_separate)

    lines = text.split('\n')
    toc_entries = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('#'):
            level = 0
            heading_text = stripped
            while heading_text.startswith('#'):
                level += 1
                heading_text = heading_text[1:]
            heading_text = heading_text.strip()
            if heading_text and heading_text.lower() != "employee bifurcation":
                toc_entries.append((level, heading_text))

    for level, heading_text in toc_entries:
        toc_para = doc.add_paragraph()
        indent = (level - 1) * 0.3
        toc_para.paragraph_format.left_indent = Inches(indent)
        toc_para.paragraph_format.space_before = Pt(2)
        toc_para.paragraph_format.space_after = Pt(2)

        run = toc_para.add_run(heading_text)

        if level == 1:
            run.bold = True
            run.font.size = Pt(13)
            run.font.color.rgb = RGBColor(46, 116, 181)  # Blue from sample document
        elif level == 2:
            run.bold = True
            run.font.size = Pt(11)
            run.font.color.rgb = RGBColor(46, 116, 181)  # Blue from sample document
        elif level == 3:
            run.font.size = Pt(10)
            run.font.color.rgb = RGBColor(89, 89, 89)
        else:
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(120, 120, 120)

    run_end = paragraph.add_run()
    fldChar_end = OxmlElement('w:fldChar')
    fldChar_end.set(qn('w:fldCharType'), 'end')
    run_end._r.append(fldChar_end)

    from docx.enum.text import WD_BREAK
    page_break_para = doc.add_paragraph()
    run = page_break_para.add_run()
    run.add_break(WD_BREAK.PAGE)


async def write_md_to_word(text: str, path: str) -> str:
    """Converts Markdown text to a DOCX file using Virgin Media O2 template when available.

    When template is found (DOCX_TEMPLATE_PATH or backend/assets or Downloads):
    loads template, keeps cover/TOC/styles/headers/footers, clears body from first H1,
    replaces template company name with report title, inserts content with template styles.
    """
    task = uuid.uuid4().hex
    file_path = f"{path}/{task}.docx"

    try:
        from docx import Document
        from docx.shared import Pt, Inches

        template_path = _get_docx_template_path()
        if template_path:
            doc = Document(template_path)
            _strip_heading_styles_from_template(doc)
            _clear_body_from_first_heading1(doc)
            report_title = _extract_report_title_from_markdown(text)
            if report_title:
                _replace_document_title(doc, report_title)
            _insert_executive_summary_before_toc(doc, text)
            _add_markdown_content_to_doc(doc, text, use_template_styles=True)
            doc.save(file_path)
            print(f"Report written to {file_path} (template: {template_path})")
            return urllib.parse.quote(file_path)

        doc = Document()
        style = doc.styles['Normal']
        font = style.font
        font.name = 'Calibri'
        font.size = Pt(10)
        for section in doc.sections:
            section.top_margin = Inches(0.5)
            section.bottom_margin = Inches(0.5)
            section.left_margin = Inches(0.875)
            section.right_margin = Inches(0.8125)
        _add_header_and_footer(doc)
        _add_executive_summary_page(doc, text)
        _add_table_of_contents(doc, text)
        _add_markdown_content_to_doc(doc, text)
        doc.save(file_path)
        print(f"Report written to {file_path}")
        return urllib.parse.quote(file_path)

    except Exception as e:
        print(f"Error in converting Markdown to DOCX: {e}")
        import traceback
        traceback.print_exc()
        return ""
