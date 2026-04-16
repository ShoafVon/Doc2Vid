"""PowerPoint (PPTX) parser using python-pptx.

Extracts slide titles, bullet points, code blocks, and notes from
PowerPoint presentations and converts them into a KnowledgeTree.
"""

import re
import uuid

from pptx import Presentation
from pptx.util import Pt

from app.pipeline.types import (
    CodeBlock,
    KnowledgeNode,
    KnowledgeTree,
    TextSegment,
)

# Detect code: monospace fonts or text that looks like code
MONOSPACE_KEYWORDS = {"courier", "consolas", "source code", "fira code", "jetbrains", "mono"}


def parse_pptx(file_path: str, title: str = "") -> KnowledgeTree:
    """Parse a PPTX presentation into a KnowledgeTree.

    Each slide becomes a node:
    - Slide title → heading
    - Bullet points → text segments (nested bullets become sub-nodes)
    - Code blocks → code blocks (detected by font or content pattern)
    - Speaker notes → additional text content
    """
    prs = Presentation(file_path)

    if not title:
        title = _infer_title(prs) or "Untitled Presentation"

    root_nodes: list[KnowledgeNode] = []
    # Stack of (indent_level, node) for bullet hierarchy
    bullet_stack: list[tuple[int, KnowledgeNode]] = []

    for slide_idx, slide in enumerate(prs.slides):
        slide_title = _get_slide_title(slide)
        if not slide_title:
            slide_title = f"Slide {slide_idx + 1}"

        # Create slide-level node
        slide_node = KnowledgeNode(
            id=str(uuid.uuid4())[:8],
            title=slide_title,
            content_type="heading",
            text_segments=[TextSegment(text=slide_title, heading_level=2)],
        )
        root_nodes.append(slide_node)

        # Reset bullet stack per slide
        bullet_stack.clear()

        # Process text shapes
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            # Skip the title shape (usually the first shape, marked as title)
            if shape.is_placeholder and shape.placeholder_format.type is not None:
                from pptx.enum.shapes import PP_PLACEHOLDER
                ph_type = shape.placeholder_format.type
                # Skip title placeholders (type 0 or TITLE)
                if ph_type in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE):
                    continue

            text_frame = shape.text_frame
            for paragraph in text_frame.paragraphs:
                text = paragraph.text.strip()
                if not text:
                    continue

                # Get indentation level from paragraph level
                indent_level = paragraph.level or 0
                font_size = _get_paragraph_font_size(paragraph)
                is_code = _is_code_paragraph(paragraph)

                if is_code:
                    _add_code_to_current(slide_node, bullet_stack, indent_level, text)
                elif _is_bullet_like(text):
                    _add_bullet_to_tree(slide_node, bullet_stack, indent_level, text)
                else:
                    # Regular text (not bullet)
                    _add_regular_text(slide_node, bullet_stack, indent_level, text, font_size)

        # Process speaker notes
        notes_slide = slide.notes_slide
        if notes_slide and notes_slide.notes_text_frame:
            notes_text = notes_slide.notes_text_frame.text.strip()
            if notes_text:
                slide_node.text_segments.append(
                    TextSegment(text=f"[Notes] {notes_text}", heading_level=0)
                )

    return KnowledgeTree(
        id=str(uuid.uuid4())[:8],
        title=title,
        source_type="pptx",
        root_nodes=root_nodes,
    )


def _get_slide_title(slide) -> str:
    """Extract slide title from placeholder shapes."""
    from pptx.enum.shapes import PP_PLACEHOLDER
    for shape in slide.shapes:
        if shape.is_placeholder and shape.has_text_frame:
            ph_type = shape.placeholder_format.type
            if ph_type in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE):
                return shape.text_frame.text.strip()
    return ""


def _get_paragraph_font_size(paragraph) -> float:
    """Get the font size of the first run in a paragraph."""
    if paragraph.runs:
        font_size = paragraph.runs[0].font.size
        if font_size:
            return font_size / Pt(1)  # Convert EMU to points
    return 12.0  # default


def _is_code_paragraph(paragraph) -> bool:
    """Detect if a paragraph is code based on font or content."""
    for run in paragraph.runs:
        font_name = (run.font.name or "").lower()
        if any(kw in font_name for kw in MONOSPACE_KEYWORDS):
            return True
    # Content heuristic: starts with common code patterns
    text = paragraph.text.strip()
    code_patterns = [
        r"^def\s+\w+\(",
        r"^class\s+\w+",
        r"^import\s+\w+",
        r"^from\s+\w+\s+import",
        r"^[a-z_]+\s*=\s*[\[\{\"']",
        r"^\s*(for|while|if|elif|else|try|except|with|return)\b",
    ]
    for pattern in code_patterns:
        if re.match(pattern, text):
            return True
    return False


def _is_bullet_like(text: str) -> bool:
    """Check if text looks like a bullet point."""
    stripped = text.lstrip()
    if stripped.startswith(("•", "●", "○", "■", "▪", "▫", "-", "*")):
        return True
    if re.match(r"^\d+[\.\)]\s", stripped):
        return True
    return False


def _clean_bullet(text: str) -> str:
    """Remove bullet markers from text."""
    stripped = text.lstrip()
    stripped = re.sub(r"^[•●○■▪▫\-\*]\s*", "", stripped)
    stripped = re.sub(r"^\d+[\.\)]\s*", "", stripped)
    return stripped


def _add_bullet_to_tree(
    slide_node: KnowledgeNode,
    bullet_stack: list[tuple[int, KnowledgeNode]],
    indent_level: int,
    text: str,
):
    """Add a bullet point as a child node, respecting indentation hierarchy."""
    cleaned = _clean_bullet(text)
    child_node = KnowledgeNode(
        id=str(uuid.uuid4())[:8],
        title=cleaned,
        content_type="list",
        text_segments=[TextSegment(text=cleaned, heading_level=0)],
    )

    # Find appropriate parent in stack
    while bullet_stack and bullet_stack[-1][0] >= indent_level:
        bullet_stack.pop()

    if bullet_stack:
        bullet_stack[-1][1].children.append(child_node)
    else:
        slide_node.children.append(child_node)

    bullet_stack.append((indent_level, child_node))


def _add_code_to_current(
    slide_node: KnowledgeNode,
    bullet_stack: list[tuple[int, KnowledgeNode]],
    indent_level: int,
    text: str,
):
    """Add code text as a code block to current node."""
    target = slide_node
    if bullet_stack:
        target = bullet_stack[-1][1]
    target.code_blocks.append(CodeBlock(language="text", code=text))


def _add_regular_text(
    slide_node: KnowledgeNode,
    bullet_stack: list[tuple[int, KnowledgeNode]],
    indent_level: int,
    text: str,
    font_size: float,
):
    """Add regular (non-bullet) text to current node."""
    target = slide_node
    if bullet_stack:
        target = bullet_stack[-1][1]

    # Merge with existing text
    if target.text_segments:
        target.text_segments[0].text += " " + text
    else:
        target.text_segments.append(TextSegment(text=text, heading_level=0))


def _infer_title(prs: Presentation) -> str:
    """Try to infer presentation title from the first slide."""
    if prs.slides:
        title = _get_slide_title(prs.slides[0])
        if title:
            return title
    return ""
