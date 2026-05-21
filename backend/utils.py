import aiofiles
import urllib
import mistune
import os
import re
import zipfile
import io

# Instruction lines that must not appear in the report or Word output (removed from prompt template)
# Match full line (with or without leading "- ") so we don't remove legitimate content
_REPORT_INSTRUCTION_PATTERNS = (
    "List ALL URLs used in the report as hyperlinks in markdown format:",
    "Group sources by category (Primary, Financial, Contact Info, News, Company Info)",
    "Provide brief descriptions for each source explaining what information was obtained",
    "Ensure NO duplicate sources - each URL should appear only once",
    "Include at least 10-15 sources for a comprehensive report",
    "All URLs MUST be clickable hyperlinks in the format [text](url)",
    "All URLs MUST be clickable hyperlinks in the format [text](URL)",
)


def strip_report_instruction_lines(text: str) -> str:
    """Remove instruction lines from report text so they do not appear in MD, PDF, or DOCX."""
    if not text or not isinstance(text, str):
        return text
    lines = text.split("\n")
    out = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            out.append(line)
            continue
        normalized = stripped.lstrip("- ").strip()
        skip = any(normalized == p for p in _REPORT_INSTRUCTION_PATTERNS)
        if not skip:
            out.append(line)
    cleaned = "\n".join(out)
    cleaned = _sanitize_report_sections(cleaned)
    return _normalize_source_link_labels(cleaned)


def _heading_level(line: str) -> int:
    stripped = line.strip()
    if not stripped.startswith("#"):
        return 0
    return len(stripped) - len(stripped.lstrip("#"))


def _is_employee_bifurcation_heading(line: str) -> bool:
    stripped = line.strip().lower()
    if not stripped.startswith("#"):
        return False
    title = stripped.lstrip("#").strip()
    return title.startswith("employee bifurcation")


def _is_leadership_heading(line: str) -> bool:
    stripped = line.strip().lower()
    if not stripped.startswith("#"):
        return False
    title = stripped.lstrip("#").strip()
    return title in {"key decision makers", "influencers"}


def _strip_leadership_contact_columns(section_lines: list[str]) -> list[str]:
    """Remove Email/Phone columns from leadership markdown tables."""
    out: list[str] = []
    i = 0
    while i < len(section_lines):
        current = section_lines[i]
        stripped = current.strip()
        if not stripped.startswith("|"):
            out.append(current)
            i += 1
            continue

        table_block: list[str] = []
        while i < len(section_lines) and section_lines[i].strip().startswith("|"):
            table_block.append(section_lines[i])
            i += 1

        if len(table_block) < 2:
            out.extend(table_block)
            continue

        header_cells = [c.strip() for c in table_block[0].strip().strip("|").split("|")]
        remove_idx = {idx for idx, name in enumerate(header_cells) if name.lower() in {"email", "phone"}}

        if not remove_idx:
            out.extend(table_block)
            continue

        keep_idx = [idx for idx in range(len(header_cells)) if idx not in remove_idx]

        def _parse_row(row: str) -> list[str]:
            return [c.strip() for c in row.strip().strip("|").split("|")]

        def _build_row(cells: list[str]) -> str:
            return "| " + " | ".join(cells) + " |"

        def _extract_url(cell: str) -> str:
            link_match = re.search(r"\[[^\]]*\]\((https?://[^)\s]+)\)", cell)
            if link_match:
                return link_match.group(1)
            bare_match = re.search(r"(https?://[^\s<>\])]+)", cell)
            if bare_match:
                return bare_match.group(1)
            return ""

        def _clean_person_name(value: str) -> str:
            # Remove markdown wrappers but keep the displayed name text.
            plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
            plain = re.sub(r"[*_`]", "", plain).strip()
            return plain

        new_header = _build_row([header_cells[idx] for idx in keep_idx])
        out.append(new_header)
        out.append(_build_row(["---" for _ in keep_idx]))

        kept_headers = [header_cells[idx] for idx in keep_idx]
        key_people_idx = next((idx for idx, h in enumerate(kept_headers) if h.lower() == "key people"), -1)
        profile_idx = next((idx for idx, h in enumerate(kept_headers) if h.lower() == "public profile"), -1)

        for row in table_block[2:]:
            row_cells = _parse_row(row)
            if len(row_cells) < len(header_cells):
                row_cells.extend([""] * (len(header_cells) - len(row_cells)))
            trimmed = [row_cells[idx] for idx in keep_idx]

            # Ensure Public Profile shows clickable person name, not generic text like LinkedIn.
            if key_people_idx >= 0 and profile_idx >= 0 and key_people_idx < len(trimmed) and profile_idx < len(trimmed):
                person_name = _clean_person_name(trimmed[key_people_idx])
                profile_url = _extract_url(trimmed[profile_idx])
                if person_name and profile_url:
                    trimmed[profile_idx] = f"[{person_name}]({profile_url})"

            out.append(_build_row(trimmed))

    return out


def _sanitize_report_sections(text: str) -> str:
    """Remove disallowed sections and leadership contact fields from report text."""
    lines = text.split("\n")
    out: list[str] = []
    i = 0

    while i < len(lines):
        line = lines[i]
        normalized = line.strip().lower()
        if "employee bifurcation" in normalized and (
            normalized.startswith("-")
            or re.match(r"^\d+\.", normalized)
            or normalized.startswith("|")
        ):
            i += 1
            continue
        if _is_employee_bifurcation_heading(line):
            level = _heading_level(line)
            i += 1
            while i < len(lines):
                next_line = lines[i]
                next_level = _heading_level(next_line)
                if next_level and next_level <= level:
                    break
                i += 1
            continue

        if _is_leadership_heading(line):
            level = _heading_level(line)
            out.append(line)
            i += 1
            section_lines: list[str] = []
            while i < len(lines):
                next_line = lines[i]
                next_level = _heading_level(next_line)
                if next_level and next_level <= level:
                    break
                section_lines.append(next_line)
                i += 1
            out.extend(_strip_leadership_contact_columns(section_lines))
            continue

        out.append(line)
        i += 1

    return "\n".join(out)


def _normalize_source_link_labels(text: str) -> str:
    """Normalize report hyperlinks to concise site names."""
    if not text:
        return text

    display_overrides = {
        "linkedin.com": "LinkedIn",
        "wikipedia.org": "Wikipedia",
        "youtube.com": "YouTube",
        "x.com": "X",
        "twitter.com": "Twitter",
    }

    def _domain_parts(url: str) -> tuple[str, str]:
        netloc = urllib.parse.urlparse(url).netloc.lower()
        host = netloc.split("@")[-1].split(":")[0]
        if host.startswith("www."):
            host = host[4:]
        parts = [p for p in host.split(".") if p]
        second_level_markers = {"co", "com", "org", "net", "gov", "ac"}
        if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in second_level_markers:
            root = parts[-3]
        elif len(parts) >= 2:
            root = parts[-2]
        elif parts:
            root = parts[0]
        else:
            root = ""
        return host, root

    def _display_name(url: str) -> str:
        host, root = _domain_parts(url)
        if not host:
            return "Source"
        if host in display_overrides:
            return display_overrides[host]
        return root.capitalize() if root else "Source"

    def _normalize_token(value: str) -> str:
        return re.sub(r"[^a-z0-9]", "", value.lower())

    def _replace_markdown_link(match: re.Match) -> str:
        url = match.group(2)
        return f"[{_display_name(url)}]({url})"

    normalized = re.sub(
        r"(?<!!)\[([^\]]+)\]\((https?://[^)\s]+)\)",
        _replace_markdown_link,
        text,
    )

    bare_url_pattern = re.compile(r"(?<!\]\()(?P<url>https?://[^\s<>\])]+)")
    normalized = bare_url_pattern.sub(
        lambda m: f"[{_display_name(m.group('url'))}]({m.group('url')})",
        normalized,
    )

    # Deduplicate patterns like: "Cisco[Cisco](https://...)" -> "[Cisco](https://...)"
    dup_link_pattern = re.compile(
        r"(?P<prefix>\b[A-Za-z][A-Za-z0-9&.\- ]{0,40})\s*"
        r"\[(?P<label>[^\]]+)\]\((?P<url>https?://[^)\s]+)\)"
    )

    def _dedupe_prefix_link(match: re.Match) -> str:
        prefix = match.group("prefix").strip()
        label = match.group("label").strip()
        url = match.group("url")
        site_name = _display_name(url)

        prefix_words = [w for w in prefix.split() if w]
        if len(prefix_words) > 3:
            return match.group(0)

        norm_prefix = _normalize_token(prefix)
        norm_label = _normalize_token(label)
        norm_site = _normalize_token(site_name)

        if not norm_prefix:
            return match.group(0)

        if norm_prefix == norm_label or norm_prefix == norm_site:
            return f"[{site_name}]({url})"

        return match.group(0)

    return dup_link_pattern.sub(_dedupe_prefix_link, normalized)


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

async def write_text_to_md(text: str, filename: str = "") -> str:
    """Writes text to a Markdown file and returns the file path.

    Args:
        text (str): Text to write to the Markdown file.

    Returns:
        str: The file path of the generated Markdown file.
    """
    file_path = f"outputs/{filename[:60]}.md"
    await write_to_file(file_path, text)
    return urllib.parse.quote(file_path)


async def generate_accuracy_report(report_text: str, filename: str = "") -> str:
    """Analyze the research report and generate an accuracy assessment for each section.

    Parses the markdown report into sections, evaluates source citations,
    content quality, and generates a downloadable accuracy report.

    Args:
        report_text (str): The full markdown report text.
        filename (str): Base filename for the output file.

    Returns:
        str: The URL-encoded file path of the generated accuracy report.
    """
    import json as _json
    from datetime import datetime as _dt
    from urllib.parse import urlparse

    sections = _parse_report_sections(report_text)
    all_urls = _extract_all_urls(report_text)
    total_sources = len(set(all_urls))

    accuracy_data = {
        "generated_at": _dt.now().isoformat(),
        "report_summary": {
            "total_sections": len(sections),
            "total_unique_sources": total_sources,
            "total_citations_found": len(all_urls),
        },
        "sections": [],
    }

    for section in sections:
        title = section["title"]
        content = section["content"]
        level = section["level"]

        section_urls = _extract_all_urls(content)
        unique_urls = list(set(section_urls))
        domains = list(set(urlparse(u).netloc for u in unique_urls if urlparse(u).netloc))

        word_count = len(content.split())
        has_data_points = bool(re.search(r'\d+[\.,]?\d*\s*(%|percent|billion|million|thousand|USD|EUR|GBP)', content, re.IGNORECASE))
        has_quotes = bool(re.search(r'[""\u201c\u201d].*?[""\u201c\u201d]', content))
        has_statistics = bool(re.search(r'\d{1,3}(,\d{3})*(\.\d+)?%', content))

        citation_count = len(section_urls)
        source_diversity = len(domains)

        # Accuracy scoring rubric
        score = 0
        factors = []

        if citation_count == 0:
            factors.append({"factor": "No citations", "impact": "low", "detail": "Section has no source references"})
        elif citation_count == 1:
            score += 15
            factors.append({"factor": "Single citation", "impact": "medium", "detail": "Only one source referenced"})
        elif citation_count <= 3:
            score += 30
            factors.append({"factor": "Multiple citations", "impact": "positive", "detail": f"{citation_count} sources referenced"})
        else:
            score += 40
            factors.append({"factor": "Well-cited", "impact": "positive", "detail": f"{citation_count} sources referenced"})

        if source_diversity >= 3:
            score += 20
            factors.append({"factor": "Diverse sources", "impact": "positive", "detail": f"Sources from {source_diversity} different domains"})
        elif source_diversity >= 2:
            score += 10
            factors.append({"factor": "Some source diversity", "impact": "medium", "detail": f"Sources from {source_diversity} domains"})
        elif source_diversity == 1:
            score += 5
            factors.append({"factor": "Single domain", "impact": "low", "detail": "All sources from one domain"})

        if has_data_points:
            score += 15
            factors.append({"factor": "Contains data points", "impact": "positive", "detail": "Includes numerical data or statistics"})

        if has_statistics:
            score += 10
            factors.append({"factor": "Statistical evidence", "impact": "positive", "detail": "Contains percentage-based statistics"})

        if has_quotes:
            score += 5
            factors.append({"factor": "Contains quotes", "impact": "positive", "detail": "Includes quoted material"})

        if word_count > 100:
            score += 10
            factors.append({"factor": "Substantial content", "impact": "positive", "detail": f"{word_count} words"})
        elif word_count > 50:
            score += 5
            factors.append({"factor": "Moderate content", "impact": "medium", "detail": f"{word_count} words"})

        score = min(score, 100)

        if score >= 75:
            rating = "High"
        elif score >= 50:
            rating = "Medium"
        elif score >= 25:
            rating = "Low"
        else:
            rating = "Very Low"

        section_data = {
            "section_title": title,
            "heading_level": level,
            "accuracy_score": score,
            "accuracy_rating": rating,
            "word_count": word_count,
            "citations": {
                "count": citation_count,
                "unique_sources": len(unique_urls),
                "source_domains": domains,
                "urls": unique_urls,
            },
            "content_quality": {
                "has_data_points": has_data_points,
                "has_statistics": has_statistics,
                "has_quotes": has_quotes,
            },
            "scoring_factors": factors,
        }
        accuracy_data["sections"].append(section_data)

    # Calculate overall accuracy
    if accuracy_data["sections"]:
        scores = [s["accuracy_score"] for s in accuracy_data["sections"]]
        avg_score = sum(scores) / len(scores)
        accuracy_data["report_summary"]["overall_accuracy_score"] = round(avg_score, 1)
        if avg_score >= 75:
            accuracy_data["report_summary"]["overall_rating"] = "High"
        elif avg_score >= 50:
            accuracy_data["report_summary"]["overall_rating"] = "Medium"
        elif avg_score >= 25:
            accuracy_data["report_summary"]["overall_rating"] = "Low"
        else:
            accuracy_data["report_summary"]["overall_rating"] = "Very Low"
    else:
        accuracy_data["report_summary"]["overall_accuracy_score"] = 0
        accuracy_data["report_summary"]["overall_rating"] = "N/A"

    # Generate readable markdown output
    md_lines = []
    md_lines.append("# Accuracy Report\n")
    md_lines.append(f"**Generated:** {accuracy_data['generated_at']}\n")
    md_lines.append("---\n")
    md_lines.append("## Overall Summary\n")
    summary = accuracy_data["report_summary"]
    md_lines.append(f"| Metric | Value |")
    md_lines.append(f"|--------|-------|")
    md_lines.append(f"| **Overall Accuracy Score** | **{summary['overall_accuracy_score']}/100** |")
    md_lines.append(f"| **Overall Rating** | **{summary['overall_rating']}** |")
    md_lines.append(f"| Total Sections | {summary['total_sections']} |")
    md_lines.append(f"| Total Unique Sources | {summary['total_unique_sources']} |")
    md_lines.append(f"| Total Citations Found | {summary['total_citations_found']} |")
    md_lines.append("")
    md_lines.append("---\n")
    md_lines.append("## Section-by-Section Analysis\n")

    for i, sec in enumerate(accuracy_data["sections"], 1):
        md_lines.append(f"### {i}. {sec['section_title']}\n")
        md_lines.append(f"| Metric | Value |")
        md_lines.append(f"|--------|-------|")
        md_lines.append(f"| **Accuracy Score** | **{sec['accuracy_score']}/100** |")
        md_lines.append(f"| **Rating** | **{sec['accuracy_rating']}** |")
        md_lines.append(f"| Word Count | {sec['word_count']} |")
        md_lines.append(f"| Citations | {sec['citations']['count']} |")
        md_lines.append(f"| Unique Sources | {sec['citations']['unique_sources']} |")
        md_lines.append(f"| Source Domains | {len(sec['citations']['source_domains'])} |")
        md_lines.append(f"| Has Data Points | {'Yes' if sec['content_quality']['has_data_points'] else 'No'} |")
        md_lines.append(f"| Has Statistics | {'Yes' if sec['content_quality']['has_statistics'] else 'No'} |")
        md_lines.append(f"| Has Quotes | {'Yes' if sec['content_quality']['has_quotes'] else 'No'} |")
        md_lines.append("")

        if sec["citations"]["source_domains"]:
            md_lines.append("**Source Domains:**")
            for domain in sec["citations"]["source_domains"]:
                md_lines.append(f"- {domain}")
            md_lines.append("")

        if sec["scoring_factors"]:
            md_lines.append("**Scoring Factors:**")
            for factor in sec["scoring_factors"]:
                icon = "+" if factor["impact"] == "positive" else ("-" if factor["impact"] == "low" else "~")
                md_lines.append(f"- [{icon}] {factor['factor']}: {factor['detail']}")
            md_lines.append("")

        md_lines.append("---\n")

    md_content = "\n".join(md_lines)

    # Write markdown file
    md_file_path = f"outputs/{filename[:60]}_accuracy.md"
    await write_to_file(md_file_path, md_content)

    # Also write JSON for programmatic access
    json_file_path = f"outputs/{filename[:60]}_accuracy.json"
    await write_to_file(json_file_path, _json.dumps(accuracy_data, indent=2))

    return urllib.parse.quote(md_file_path)


def _parse_report_sections(text: str) -> list:
    """Parse a markdown report into sections based on headings.

    Returns a list of dicts: {"title": str, "level": int, "content": str}
    """
    lines = text.split("\n")
    sections = []
    current_section = None

    for line in lines:
        heading_match = re.match(r'^(#{1,6})\s+(.+)', line)
        if heading_match:
            if current_section:
                current_section["content"] = "\n".join(current_section["_lines"])
                del current_section["_lines"]
                sections.append(current_section)
            level = len(heading_match.group(1))
            title = heading_match.group(2).strip()
            current_section = {"title": title, "level": level, "_lines": []}
        elif current_section:
            current_section["_lines"].append(line)

    if current_section:
        current_section["content"] = "\n".join(current_section["_lines"])
        del current_section["_lines"]
        sections.append(current_section)

    if not sections and text.strip():
        sections.append({"title": "Full Report", "level": 1, "content": text})

    return sections


def _extract_all_urls(text: str) -> list:
    """Extract all URLs from markdown text (both inline links and raw URLs)."""
    # Match markdown links: [text](url)
    md_links = re.findall(r'\[([^\]]*)\]\((https?://[^)]+)\)', text)
    urls = [url for _, url in md_links]

    # Match raw URLs not already captured in markdown links
    raw_urls = re.findall(r'(?<!\()(https?://[^\s\)>\]]+)', text)
    urls.extend(raw_urls)

    return urls


def _preprocess_images_for_pdf(text: str) -> str:
    """Convert web image URLs to absolute file paths for PDF generation.
    
    Transforms /outputs/images/... URLs to absolute file:// paths that
    weasyprint can resolve.
    """
    import re
    
    base_path = os.path.abspath(".")
    
    # Pattern to find markdown images with /outputs/ URLs
    def replace_image_url(match):
        alt_text = match.group(1)
        url = match.group(2)
        
        # Convert /outputs/... to absolute path
        if url.startswith("/outputs/"):
            abs_path = os.path.join(base_path, url.lstrip("/"))
            return f"![{alt_text}]({abs_path})"
        return match.group(0)
    
    # Match ![alt text](/outputs/images/...)
    pattern = r'!\[([^\]]*)\]\((/outputs/[^)]+)\)'
    return re.sub(pattern, replace_image_url, text)


async def write_md_to_pdf(text: str, filename: str = "") -> str:
    """Converts Markdown text to a PDF file and returns the file path.

    Args:
        text (str): Markdown text to convert.

    Returns:
        str: The encoded file path of the generated PDF.
    """
    file_path = f"outputs/{filename[:60]}.pdf"

    try:
        # Resolve css path relative to this backend module to avoid
        # dependency on the current working directory.
        current_dir = os.path.dirname(os.path.abspath(__file__))
        css_path = os.path.join(current_dir, "styles", "pdf_styles.css")
        
        # Preprocess image URLs for PDF compatibility
        processed_text = _preprocess_images_for_pdf(text)
        
        # Set base_url to current directory for resolving any remaining relative paths
        base_url = os.path.abspath(".")

        from md2pdf.core import md2pdf
        md2pdf(file_path,
               md_content=processed_text,
               # md_file_path=f"{file_path}.md",
               css_file_path=css_path,
               base_url=base_url)
        print(f"Report written to {file_path}")
    except Exception as e:
        print(f"Error in converting Markdown to PDF: {e}")
        return ""

    encoded_file_path = urllib.parse.quote(file_path)
    return encoded_file_path

def _parse_markdown_table(table_text: str):
    """Parse a markdown table into headers and rows.
    
    Args:
        table_text: The markdown table text (lines joined by newline).
        
    Returns:
        Tuple of (headers: list[str], rows: list[list[str]]) or None if not a valid table.
    """
    lines = [line.strip() for line in table_text.strip().split('\n') if line.strip()]
    if len(lines) < 2:
        return None
    
    # Parse header row
    header_line = lines[0]
    if not header_line.startswith('|') or not header_line.endswith('|'):
        return None
    headers = [cell.strip() for cell in header_line.strip('|').split('|')]
    
    # Check separator row (line with dashes like |---|---|)
    separator = lines[1]
    if not re.match(r'^[\|\s\-:]+$', separator):
        return None
    
    # Parse data rows
    rows = []
    for line in lines[2:]:
        if line.startswith('|') and line.endswith('|'):
            cells = [cell.strip() for cell in line.strip('|').split('|')]
            # Pad or trim cells to match header count
            while len(cells) < len(headers):
                cells.append('')
            cells = cells[:len(headers)]
            rows.append(cells)
    
    return headers, rows


def _add_hyperlink(paragraph, text: str, url: str):
    """Add a hyperlink to a paragraph.
    
    Args:
        paragraph: The python-docx Paragraph object.
        text: The link text to display.
        url: The URL to link to.
    """
    from docx.shared import Pt, RGBColor
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls, qn
    
    part = paragraph.part
    r_id = part.relate_to(url, 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink', is_external=True)
    
    # Create hyperlink XML with run and formatting inside
    # Escape XML special characters in text
    escaped_text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    
    hyperlink_xml = (
        f'<w:hyperlink r:id="{r_id}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        f'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:r><w:rPr><w:color w:val="0000FF"/><w:u w:val="single"/><w:sz w:val="20"/></w:rPr>'
        f'<w:t>{escaped_text}</w:t></w:r>'
        f'</w:hyperlink>'
    )
    hyperlink = parse_xml(hyperlink_xml)
    
    # Append to paragraph
    paragraph._element.append(hyperlink)
    
    # Return None since we can't easily return a run object from XML
    return None


def _add_table_to_doc(doc, headers, rows):
    """Add a properly formatted table to a Word document.
    
    Creates a professional-looking table with bold white headers on dark blue
    background, alternating row colors, and proper cell padding.
    
    Args:
        doc: The python-docx Document object.
        headers: List of header strings.
        rows: List of row data (each row is a list of strings).
    """
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor, Cm
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn, nsdecls
    from docx.oxml import parse_xml
    
    # Create table with header row + data rows
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    # Style header row - bold white text on dark blue background
    header_row = table.rows[0]
    for i, header_text in enumerate(headers):
        cell = header_row.cells[i]
        cell.text = ''
        paragraph = cell.paragraphs[0]
        paragraph.paragraph_format.space_before = Pt(2)
        paragraph.paragraph_format.space_after = Pt(2)
        run = paragraph.add_run(header_text)
        run.bold = True
        run.font.size = Pt(10)
        run.font.name = 'Calibri'
        run.font.color.rgb = RGBColor(255, 255, 255)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        # Dark blue background for header
        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="2F5496" w:val="clear"/>')
        cell._tc.get_or_add_tcPr().append(shading)
    
    # Style data rows
    for row_idx, row_data in enumerate(rows):
        row = table.rows[row_idx + 1]
        for col_idx, cell_text in enumerate(row_data):
            cell = row.cells[col_idx]
            cell.text = ''
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = Pt(1)
            paragraph.paragraph_format.space_after = Pt(1)
            
            # Check if cell text contains a hyperlink [text](url)
            hyperlink_match = re.match(r'^(.*?)\[([^\]]+)\]\((https?://[^)]+)\)(.*?)$', cell_text)
            if hyperlink_match:
                # Cell contains a hyperlink - add formatted content with hyperlink
                before_link = hyperlink_match.group(1)
                link_text = hyperlink_match.group(2)
                link_url = hyperlink_match.group(3)
                after_link = hyperlink_match.group(4)
                
                if before_link:
                    run_before = paragraph.add_run(before_link)
                    run_before.font.size = Pt(9)
                    run_before.font.name = 'Calibri'
                
                # Add hyperlink using helper function
                _add_hyperlink(paragraph, link_text, link_url)
                # Update font size for the hyperlink run
                for run in paragraph.runs:
                    if run.font.underline and run.font.color.rgb == RGBColor(0, 0, 255):
                        run.font.size = Pt(9)
                        run.font.name = 'Calibri'
                
                if after_link:
                    run_after = paragraph.add_run(after_link)
                    run_after.font.size = Pt(9)
                    run_after.font.name = 'Calibri'
            # Check if cell text is bold (e.g., **Total**)
            elif cell_text.startswith('**') and cell_text.endswith('**'):
                clean_text = cell_text.strip('*')
                run = paragraph.add_run(clean_text)
                run.bold = True
                run.font.size = Pt(9)
                run.font.name = 'Calibri'
            else:
                # Check if cell contains plain URL (http:// or https://)
                url_pattern = r'(https?://[^\s]+)'
                if re.search(url_pattern, cell_text):
                    # Contains URL - convert to hyperlink
                    parts = re.split(url_pattern, cell_text)
                    for part in parts:
                        if re.match(url_pattern, part):
                            # This is a URL - make it a hyperlink
                            _add_hyperlink(paragraph, part, part)
                            # Update font size for the hyperlink run
                            for run in paragraph.runs:
                                if run.font.underline and run.font.color.rgb == RGBColor(0, 0, 255):
                                    run.font.size = Pt(9)
                                    run.font.name = 'Calibri'
                        elif part:
                            # Regular text
                            run = paragraph.add_run(part)
                            run.font.size = Pt(9)
                            run.font.name = 'Calibri'
                else:
                    # Regular text - use formatted runs to handle markdown
                    _add_formatted_runs(paragraph, cell_text)
                    # Ensure font size is set for all runs
                    for run in paragraph.runs:
                        if not run.font.size:
                            run.font.size = Pt(9)
                        if not run.font.name:
                            run.font.name = 'Calibri'
            
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            
            # Alternate row shading for readability
            if row_idx % 2 == 0:
                shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="D6E4F0" w:val="clear"/>')
                cell._tc.get_or_add_tcPr().append(shading)
    
    # Auto-fit table width
    table.autofit = True
    
    # Add spacing after table
    doc.add_paragraph('')


def _is_next_content_table(lines, start_idx):
    """Check if the next non-empty content after start_idx is a markdown table."""
    j = start_idx
    while j < len(lines):
        s = lines[j].strip()
        if not s:
            j += 1
            continue
        return s.startswith('|')
    return False


def _get_docx_template_path():
    """Return path to the company profile DOCX template.
    Supports RSI_Company_Profile_Panasonic Connect.docx and Virgin Media O2 (UK).docx.
    """
    import os as _os
    # 1) Environment variable
    path = _os.environ.get("DOCX_TEMPLATE_PATH", "").strip()
    if path and _os.path.isfile(path):
        return path
    # 2) backend/assets
    current_dir = _os.path.dirname(_os.path.abspath(__file__))
    for name in (
        "Company_Profile_Template.docx",
        "RSI_Company_Profile_Panasonic_Connect.docx",
        "Virgin_Media_O2_UK.docx",
    ):
        candidate = _os.path.join(current_dir, "assets", name)
        if _os.path.isfile(candidate):
            return candidate
    # 3) User's Downloads folder (prefer Panasonic template, then Virgin Media O2)
    try:
        downloads = _os.path.join(_os.path.expanduser("~"), "Downloads")
        for name in ("RSI_Company_Profile_Panasonic Connect.docx", "Virgin Media O2 (UK).docx"):
            fallback = _os.path.join(downloads, name)
            if _os.path.isfile(fallback):
                return fallback
    except Exception:
        pass
    return ""


def _get_paragraph_style_id(paragraph):
    """Get the style id (e.g. 'Heading 1') from a paragraph's XML."""
    from docx.oxml.ns import qn
    pPr = paragraph._element.find(qn("w:pPr"))
    if pPr is None:
        return None
    pStyle = pPr.find(qn("w:pStyle"))
    if pStyle is None:
        return None
    return pStyle.get(qn("w:val"))


def _strip_heading_styles_from_template(doc):
    """Remove numbering, page-break-before from Heading styles AND disconnect
    the numbering definition's pStyle links so headings never get auto-numbered.
    """
    from docx.oxml.ns import qn
    # 1) Strip numPr and pageBreakBefore from heading style definitions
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
    # 2) Remove pStyle links from ALL numbering definitions so that no
    #    abstract numbering auto-applies to Heading paragraphs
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
    """Remove all body content from the first main section to the end.
    Detects either first 'Heading 1' paragraph (Virgin Media O2) or first
    paragraph whose text starts with 'About ' (RSI Panasonic Connect template).
    Keeps cover page and Table of Contents.
    """
    from docx.oxml.ns import qn
    body = doc.element.body
    children = list(body)
    start_index = None
    for idx, child in enumerate(children):
        if child.tag != qn("w:p"):
            continue
        pStyle = None
        pPr = child.find(qn("w:pPr"))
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
    if start_index is None:
        return
    last_idx = len(children) - 1
    for i in range(last_idx, start_index - 1, -1):
        if i == last_idx and children[i].tag == qn("w:sectPr"):
            continue
        body.remove(children[i])


def _replace_text_in_docx_zip(file_path: str, new_title: str) -> None:
    """Replace template company names with new_title in the saved DOCX at XML level.
    Opens the DOCX as ZIP and replaces text in document.xml and all header/footer XML parts.
    This catches cover page, TOC, and any text in shapes/text boxes that python-docx misses.
    Also handles text split across multiple w:t elements (e.g. 'Panasonic</w:t><w:t> Connect').
    """
    if not new_title or not new_title.strip():
        return
    title = new_title.strip()
    # Explicit (old, new) pairs so we can do "About X" -> "About <title>"
    replace_pairs = [
        ("Vendors engaged with Panasonic North America", ""),
        ("About Panasonic Connect", "About " + title),
        ("Parent Organization- Panasonic Corporation North America", "Parent Organization- " + title),
        ("Parent Organization - Panasonic Corporation North America", "Parent Organization - " + title),
        ("Parent Organization- Panasonic Connect", "Parent Organization- " + title),
        ("Parent Organization - Panasonic Connect", "Parent Organization - " + title),
        ("Panasonic Connect North America", title),
        ("Panasonic Corporation North America", title),
        ("R System International", title),
        ("Virgin Media O2", title),
        ("Panasonic Connect", title),
    ]
    # Patterns for text split across two w:t elements (Word often splits runs)
    split_patterns = [
        ("Panasonic</w:t><w:t> Connect</w:t>", title + "</w:t><w:t xml:space=\"preserve\"> </w:t>"),
        ("Panasonic</w:t><w:t>Connect</w:t>", title + "</w:t><w:t xml:space=\"preserve\"></w:t>"),
        ("Panasonic Connect</w:t><w:t> North America</w:t>", title + "</w:t><w:t xml:space=\"preserve\"> </w:t>"),
    ]
    try:
        with zipfile.ZipFile(file_path, "r") as zr:
            namelist = zr.namelist()
        # Parts that contain text we need to replace
        xml_parts = [n for n in namelist if n.startswith("word/") and n.endswith(".xml")]
        if not xml_parts:
            return
        replacements_done = {}
        with zipfile.ZipFile(file_path, "r") as zr:
            for part_name in xml_parts:
                try:
                    data = zr.read(part_name)
                    try:
                        text = data.decode("utf-8")
                    except UnicodeDecodeError:
                        text = data.decode("utf-8", errors="replace")
                    original = text
                    for old, new in replace_pairs:
                        text = text.replace(old, new)
                    for old, new in split_patterns:
                        if old in text:
                            text = text.replace(old, new)
                    if text != original:
                        replacements_done[part_name] = text.encode("utf-8")
                except Exception as e:
                    print(f"Warning: could not process {part_name}: {e}")
        if not replacements_done:
            return
        # Re-open and write modified parts back (read all, then write all)
        with zipfile.ZipFile(file_path, "r") as zr:
            all_files = {name: zr.read(name) for name in zr.namelist()}
        for part_name, new_data in replacements_done.items():
            all_files[part_name] = new_data
        with zipfile.ZipFile(file_path, "w", zipfile.ZIP_DEFLATED) as zw:
            for name, data in all_files.items():
                zw.writestr(name, data)
    except Exception as e:
        print(f"Warning: post-process replace in DOCX failed: {e}")


def _replace_document_title(doc, new_title: str):
    """Replace template company name(s) with new title throughout the entire document.
    Handles Virgin Media O2, Panasonic Connect, and R System International templates.
    Searches in: body paragraphs, tables, headers, footers, and text in all elements.
    """
    if not new_title or not new_title.strip():
        return
    title = new_title.strip()
    # Replace longer phrases first to avoid partial replacements
    old_phrases = [
        "Panasonic Connect North America",
        "R System International",
        "Virgin Media O2",
        "Panasonic Connect",
    ]
    
    def replace_in_paragraph(p, old, new):
        """Replace text in a paragraph preserving formatting."""
        if old in p.text:
            # Get all runs and rebuild with replacement
            full_text = p.text
            if old in full_text:
                # Clear existing runs
                for run in p.runs:
                    run.text = ''
                # Add new text in first run
                if p.runs:
                    p.runs[0].text = full_text.replace(old, new)
                else:
                    p.add_run(full_text.replace(old, new))
    
    # Replace in all elements
    for old_phrase in old_phrases:
        # Replace in all paragraphs
        for p in doc.paragraphs:
            replace_in_paragraph(p, old_phrase, title)
        
        # Replace in all tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        replace_in_paragraph(p, old_phrase, title)
        
        # Replace in headers
        for section in doc.sections:
            header = section.header
            for p in header.paragraphs:
                replace_in_paragraph(p, old_phrase, title)
            for table in header.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for p in cell.paragraphs:
                            replace_in_paragraph(p, old_phrase, title)
        
        # Replace in footers
        for section in doc.sections:
            footer = section.footer
            for p in footer.paragraphs:
                replace_in_paragraph(p, old_phrase, title)
            for table in footer.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for p in cell.paragraphs:
                            replace_in_paragraph(p, old_phrase, title)
        
        # Also try to replace in text boxes and shapes by iterating through element tree
        try:
            from docx.oxml.text.paragraph import CT_P
            from docx.oxml.table import CT_Tbl
            from docx.text.paragraph import Paragraph
            from docx.table import Table
            
            def iter_block_items(parent):
                """Yield each paragraph and table child within parent, in document order."""
                from docx.oxml.xmlchemy import BaseOxmlElement
                if isinstance(parent, BaseOxmlElement):
                    parent_elm = parent
                else:
                    parent_elm = parent._element if hasattr(parent, '_element') else parent
                
                for child in parent_elm.iterchildren():
                    if isinstance(child, CT_P):
                        yield Paragraph(child, parent)
                    elif isinstance(child, CT_Tbl):
                        yield Table(child, parent)
            
            # Try to iterate through all block items in the document
            for item in iter_block_items(doc):
                if isinstance(item, Paragraph):
                    replace_in_paragraph(item, old_phrase, title)
                elif isinstance(item, Table):
                    for row in item.rows:
                        for cell in row.cells:
                            for p in cell.paragraphs:
                                replace_in_paragraph(p, old_phrase, title)
        except Exception as e:
            print(f"Note: Advanced element replacement encountered an issue: {e}")


def _add_markdown_content_to_doc(doc, text: str, use_template_styles: bool = False):
    """Convert markdown text to a Word document with proper formatting.
    
    Handles headings, bold/italic text, bullet points, tables, and paragraphs.
    When use_template_styles is True, uses template styles (Heading 1/2/3, Normal, etc.)
    so output matches the Virgin Media O2 template exactly.
    
    Args:
        doc: The python-docx Document object.
        text: The markdown text to convert.
        use_template_styles: If True, use template styles; no page break before headings.
    """
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import nsdecls
    from docx.oxml import parse_xml
    
    lines = text.split('\n')
    i = 0
    last_heading_text = ""
    
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        
        # Skip empty lines
        if not stripped:
            i += 1
            continue
        
        # Check if this is the start of a markdown table
        if stripped.startswith('|') and i + 1 < len(lines):
            # Collect all table lines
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
                # Not a valid table, treat as regular text
                i += 1
                continue
        
        # Headings — ALWAYS use Normal paragraph styled to look like heading.
        # Never use Heading 1/2/3 styles because the template's numbering
        # definitions auto-apply decimal numbering and page-break-before
        # to any paragraph with a Heading style, regardless of overrides.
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
            # Match RSI Panasonic Connect template: 14pt main sections, 12pt subsections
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
            if level == 1:
                run.font.size = Pt(14)
            elif level == 2:
                run.font.size = Pt(12)
            elif level == 3:
                run.font.size = Pt(11)
            else:
                run.font.size = Pt(10)
            last_heading_text = heading_text
            i += 1
            continue
        
        # Bullet points (- or *)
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
        
        # Numbered lists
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
        
        # Check if this is a bold-only line acting as a section label (e.g., **Specialties**)
        # These should be rendered as bold labels in the document
        bold_label_match = re.match(r'^\*\*(.+?)\*\*\s*$', stripped)
        if bold_label_match:
            label_text = bold_label_match.group(1)
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.space_before = Pt(6)
            paragraph.paragraph_format.space_after = Pt(2)
            run = paragraph.add_run(label_text)
            run.bold = True
            run.font.size = Pt(11)
            run.font.color.rgb = RGBColor(46, 116, 181)  # Blue from sample document
            i += 1
            continue
        
        # Check if this line is a bold label followed by content (e.g., **Sources:** [link](url))
        bold_inline_match = re.match(r'^\*\*(.+?)[:\*]*\*\*:?\s*(.+)$', stripped)
        if bold_inline_match:
            label = bold_inline_match.group(1)
            content = bold_inline_match.group(2)
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.space_before = Pt(6)
            paragraph.paragraph_format.space_after = Pt(4)
            # Add bold label with blue color for sources
            run_label = paragraph.add_run(label + ': ')
            run_label.bold = True
            run_label.font.size = Pt(10)
            if label.lower() == 'sources':
                run_label.font.color.rgb = RGBColor(46, 116, 181)  # Blue for sources label
            # Add content with formatted runs to handle hyperlinks
            _add_formatted_runs(paragraph, content)
            i += 1
            continue
        
        # Regular paragraph - collect consecutive non-special lines
        para_lines = []
        while i < len(lines):
            current = lines[i].strip()
            if (not current or 
                current.startswith('#') or 
                current.startswith('|') or 
                current.startswith('- ') or 
                current.startswith('* ') or 
                re.match(r'^\d+\.\s', current) or
                current.startswith('===') or
                re.match(r'^\*\*(.+?)\*\*\s*$', current)):
                break
            para_lines.append(current)
            i += 1
        
        if para_lines:
            full_text = ' '.join(para_lines)
            # Skip separator lines
            if full_text.strip().startswith('==='):
                continue
            paragraph = doc.add_paragraph()
            _add_formatted_runs(paragraph, full_text)
            continue
        
        i += 1


def _add_formatted_runs(paragraph, text: str):
    """Add text to a paragraph with bold and italic formatting from markdown.
    
    Handles **bold**, *italic*, and [hyperlinks](url).
    
    Args:
        paragraph: The python-docx Paragraph object.
        text: The text with markdown formatting.
    """
    from docx.shared import Pt, RGBColor
    
    # Pattern to match **bold**, *italic*, and [text](url)
    pattern = r'(\*\*(.+?)\*\*|\*(.+?)\*|\[([^\]]+)\]\(([^)]+)\)|([^*\[]+))'
    
    parts = re.findall(pattern, text)
    
    if not parts:
        run = paragraph.add_run(text)
        run.font.size = Pt(10)
        return
    
    # Track position to handle unmatched text
    last_end = 0
    for match in re.finditer(pattern, text):
        full_match = match.group(0)
        
        # Add any text before this match that wasn't captured
        start = match.start()
        if start > last_end:
            run = paragraph.add_run(text[last_end:start])
            run.font.size = Pt(10)
        last_end = match.end()
        
        if match.group(2):  # **bold**
            run = paragraph.add_run(match.group(2))
            run.bold = True
            run.font.size = Pt(10)
        elif match.group(3):  # *italic*
            run = paragraph.add_run(match.group(3))
            run.italic = True
            run.font.size = Pt(10)
        elif match.group(4) and match.group(5):  # [text](url)
            # Create actual clickable hyperlink in Word
            url = match.group(5)
            link_text = match.group(4)
            _add_hyperlink(paragraph, link_text, url)
        elif match.group(6):  # plain text
            run = paragraph.add_run(match.group(6))
            run.font.size = Pt(10)
    
    # Add any remaining text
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
    
    # Get the directory where this file is located
    current_dir = os.path.dirname(os.path.abspath(__file__))
    header_path = os.path.join(current_dir, "assets", "images", "header.png")
    footer_path = os.path.join(current_dir, "assets", "images", "footer.png")
    logo_path = os.path.join(current_dir, "assets", "images", "logo.png")
    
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
    
    print(f"[OK] Found all header/footer images:")
    print(f"  Header: {header_path}")
    print(f"  Footer: {footer_path}")
    print(f"  Logo: {logo_path}")
    
    for section in doc.sections:
        try:
            # Set up header
            header = section.header
            
            # Clear existing paragraphs from header
            while len(header.paragraphs) > 0:
                header._element.remove(header.paragraphs[0]._element)
            
            # Remove any existing tables
            for table in list(header.tables):
                header._element.remove(table._element)
            
            # Create a table in header to position header image and logo side by side
            # Headers need width parameter for tables
            header_table = header.add_table(rows=1, cols=2, width=Inches(8.0))
            header_table.columns[0].width = Inches(6.5)
            header_table.columns[1].width = Inches(1.5)
            
            # Left cell: header image
            left_cell = header_table.rows[0].cells[0]
            left_para = left_cell.paragraphs[0]
            left_para.clear()
            left_para.alignment = WD_ALIGN_PARAGRAPH.LEFT
            left_run = left_para.add_run()
            try:
                left_run.add_picture(header_path, width=Inches(6.5))
                print(f"  [OK] Added header image")
            except Exception as e:
                print(f"  [ERROR] Failed to add header image: {e}")
            
            # Right cell: logo
            right_cell = header_table.rows[0].cells[1]
            right_para = right_cell.paragraphs[0]
            right_para.clear()
            right_para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            right_run = right_para.add_run()
            try:
                right_run.add_picture(logo_path, width=Inches(1.2))
                print(f"  [OK] Added logo")
            except Exception as e:
                print(f"  [ERROR] Failed to add logo: {e}")
            
            # Set up footer
            footer = section.footer
            
            # Clear existing paragraphs from footer
            while len(footer.paragraphs) > 0:
                footer._element.remove(footer.paragraphs[0]._element)
            
            # Remove any existing tables
            for table in list(footer.tables):
                footer._element.remove(table._element)
            
            # Add footer paragraph and image
            footer_para = footer.add_paragraph()
            footer_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            footer_run = footer_para.add_run()
            try:
                footer_run.add_picture(footer_path, width=Inches(8.27))
                print(f"  [OK] Added footer image")
            except Exception as e:
                print(f"  [ERROR] Failed to add footer image: {e}")
            
            print(f"[OK] Header and footer added successfully to section")
            
        except Exception as e:
            print(f"ERROR adding header/footer to section: {e}")
            import traceback
            traceback.print_exc()


def _add_table_of_contents(doc, text: str):
    """Add a Table of Contents page at the beginning of the document.
    
    Extracts all markdown headings and bold-only labels from the text
    and creates a formatted TOC page matching the sample document structure.
    
    Args:
        doc: The python-docx Document object.
        text: The full markdown text to extract headings from.
    """
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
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
    
    # Add a Word TOC field (auto-updatable in Word with Ctrl+A then F9)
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
    
    # Extract all TOC entries: headings + bold-only labels (like **Year of Establishment**)
    lines = text.split('\n')
    toc_entries = []
    
    for line in lines:
        stripped = line.strip()
        
        # Markdown headings
        if stripped.startswith('#'):
            level = 0
            heading_text = stripped
            while heading_text.startswith('#'):
                level += 1
                heading_text = heading_text[1:]
            heading_text = heading_text.strip()
            if heading_text and heading_text.lower() != "employee bifurcation":
                toc_entries.append((level, heading_text))
        
        # Bold-only labels like **Specialties** or **Year of Establishment**
        elif re.match(r'^\*\*(.+?)\*\*\s*$', stripped):
            label = re.match(r'^\*\*(.+?)\*\*\s*$', stripped).group(1)
            # These are sub-items under the current heading, treat as level 3
            if label.strip().lower() != "employee bifurcation":
                toc_entries.append((3, label))
    
    # Add each entry as a TOC line with indentation
    for level, heading_text in toc_entries:
        toc_para = doc.add_paragraph()
        indent = (level - 1) * 0.35  # inches
        toc_para.paragraph_format.left_indent = Inches(indent)
        toc_para.paragraph_format.space_before = Pt(1)
        toc_para.paragraph_format.space_after = Pt(1)
        
        run = toc_para.add_run(heading_text)
        run.font.name = 'Calibri'
        
        if level == 1:
            run.bold = True
            run.font.size = Pt(12)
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
    
    # Close the TOC field
    run_end = paragraph.add_run()
    fldChar_end = OxmlElement('w:fldChar')
    fldChar_end.set(qn('w:fldCharType'), 'end')
    run_end._r.append(fldChar_end)
    
    # Add a page break after the TOC
    page_break_para = doc.add_paragraph()
    run = page_break_para.add_run()
    run.add_break(WD_BREAK.PAGE)


def _extract_report_title_from_markdown(text: str):
    """Extract first H1 heading from markdown to use as report/company title."""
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


async def write_md_to_word(text: str, filename: str = "") -> str:
    """Converts Markdown text to a DOCX file using the Virgin Media O2 template when available.

    When DOCX_TEMPLATE_PATH or backend/assets/Company_Profile_Template.docx exists:
    - Loads the template (cover, TOC, styles, headers/footers preserved)
    - Clears body content from first Heading 1 to end
    - Replaces template company name with report title
    - Inserts dynamic content using template styles (Heading 1/2/3, Normal, List Paragraph)
    - TOC remains auto-generated (update in Word with Ctrl+A, F9)

    Otherwise builds a document from scratch with default styling.

    Args:
        text (str): Markdown text to convert.
        filename (str): Base filename for the output file.

    Returns:
        str: The encoded file path of the generated DOCX.
    """
    text = strip_report_instruction_lines(text)
    file_path = f"outputs/{filename[:60]}.docx"

    try:
        from docx import Document
        from docx.shared import Pt, Inches
        
        template_path = _get_docx_template_path()
        use_template = bool(template_path)
        
        if use_template:
            doc = Document(template_path)
            _strip_heading_styles_from_template(doc)
            _clear_body_from_first_heading1(doc)
            report_title = _extract_report_title_from_markdown(text)
            if report_title:
                # Replace template company names in the document structure
                _replace_document_title(doc, report_title)
                # Also replace template company names in the markdown text
                # so TOC and content both show the correct company name
                old_phrases = [
                    "Panasonic Connect North America",
                    "R System International",
                    "Virgin Media O2",
                    "Panasonic Connect",
                ]
                for old_phrase in old_phrases:
                    text = text.replace(old_phrase, report_title)
            _insert_executive_summary_before_toc(doc, text)
            _add_markdown_content_to_doc(doc, text, use_template_styles=True)
            doc.save(file_path)
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"DOCX file was not created at {file_path}")
            # Replace template company name in cover page, TOC, headers, footers at XML level
            if report_title:
                _replace_text_in_docx_zip(file_path, report_title)
            print(f"Report written to {file_path} (template: {template_path})")
            return urllib.parse.quote(file_path)
        
        # No template: create document from scratch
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
        
        print("=" * 70)
        print("Adding header and footer to document...")
        print("=" * 70)
        try:
            _add_header_and_footer(doc)
            print("=" * 70)
        except Exception as e:
            print(f"ERROR: Could not add header/footer: {e}")
            import traceback
            traceback.print_exc()
            print("=" * 70)
        
        # Extract report title and replace any template company names in markdown
        report_title = _extract_report_title_from_markdown(text)
        if report_title:
            old_phrases = [
                "Panasonic Connect North America",
                "R System International",
                "Virgin Media O2",
                "Panasonic Connect",
            ]
            for old_phrase in old_phrases:
                text = text.replace(old_phrase, report_title)
        
        try:
            _add_executive_summary_page(doc, text)
            _add_table_of_contents(doc, text)
        except Exception as e:
            print(f"Warning: Could not add table of contents: {e}")
        
        _add_markdown_content_to_doc(doc, text)

        doc.save(file_path)

        # Verify the file was actually created
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"DOCX file was not created at {file_path}")

        print(f"Report written to {file_path}")

        encoded_file_path = urllib.parse.quote(file_path)
        print(f"DOCX path generated: {encoded_file_path}")
        return encoded_file_path

    except Exception as e:
        print(f"CRITICAL ERROR in converting Markdown to DOCX: {e}")
        import traceback
        traceback.print_exc()
        
        # Check if file exists (might have been created before error)
        if os.path.exists(file_path):
            encoded_file_path = urllib.parse.quote(file_path)
            print(f"File exists despite error, returning path: {encoded_file_path}")
            return encoded_file_path
        
        # Try to create a minimal DOCX file as fallback
        print("Attempting to create minimal DOCX file as fallback...")
        try:
            from docx import Document
            fallback_doc = Document()
            fallback_doc.add_paragraph("Error occurred during report generation.")
            fallback_doc.add_paragraph("\nMarkdown content:\n")
            fallback_doc.add_paragraph(text[:10000])  # First 10000 chars
            fallback_doc.save(file_path)
            
            if os.path.exists(file_path):
                encoded_file_path = urllib.parse.quote(file_path)
                print(f"Fallback DOCX created: {encoded_file_path}")
                return encoded_file_path
        except Exception as fallback_error:
            print(f"Failed to create fallback DOCX: {fallback_error}")
        
        # If all else fails, return empty string to hide download button
        print(f"ERROR: DOCX file was not created. Returning empty string to hide download button.")
        return ""