"""PDF document parser using PyMuPDF.

Extracts text structure from PDF files by analyzing font sizes and positions
to detect headings, body text, code blocks, and math content.
"""

import uuid

import fitz  # PyMuPDF

from app.pipeline.types import (
    CodeBlock,
    KnowledgeNode,
    KnowledgeTree,
    MathBlock,
    TextSegment,
)

# Font size thresholds for detecting heading levels
# Headings are typically larger than body text
HEADING_LEVELS = {
    1: 1.6,   # font_size >= body * 1.6 → h1
    2: 1.4,   # font_size >= body * 1.4 → h2
    3: 1.25,  # font_size >= body * 1.25 → h3
    4: 1.15,  # font_size >= body * 1.15 → h4
    5: 1.08,  # font_size >= body * 1.08 → h5
}

# Common monospace font names that indicate code
MONOSPACE_KEYWORDS = {"mono", "courier", "consolas", "source code", "fira code", "jetbrains"}


def parse_pdf(file_path: str, title: str = "") -> KnowledgeTree:
    """Parse a PDF document into a KnowledgeTree.

    Strategy:
    1. Extract text blocks with font metadata (size, name, flags)
    2. Detect body font size (most common size)
    3. Classify blocks as heading/code/body based on font size/name
    4. Build hierarchical tree from heading structure
    """
    doc = fitz.open(file_path)

    if not title:
        title = doc.metadata.get("title", "") or _infer_title(doc)

    # Pass 1: collect all text blocks with font info
    all_blocks = []
    for page in doc:
        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]
        for block in blocks:
            if block.get("type", 0) != 0:  # skip image blocks
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    text = span.get("text", "").strip()
                    if not text:
                        continue
                    all_blocks.append({
                        "text": text,
                        "font_size": span.get("size", 12),
                        "font_name": span.get("font", "").lower(),
                        "page": page.number,
                        "y": span.get("origin", [0, 0])[1] if span.get("origin") else 0,
                    })

    doc.close()

    if not all_blocks:
        return KnowledgeTree(
            id=str(uuid.uuid4())[:8],
            title=title or "Untitled PDF",
            source_type="pdf",
            root_nodes=[],
        )

    # Determine body font size (mode of font sizes, rounded)
    body_font_size = _find_body_font(all_blocks)

    # Pass 2: classify each block
    segments = []
    in_code = False
    code_buffer: list[str] = []

    for block in all_blocks:
        is_mono = _is_monospace_font(block["font_name"])
        heading_level = _detect_heading_level(block["font_size"], body_font_size)

        # Detect code: monospace font or small fixed-width appearance
        if is_mono and heading_level == 0:
            if not in_code:
                in_code = True
                code_buffer = [block["text"]]
            else:
                code_buffer.append(block["text"])
            continue
        elif in_code:
            # Flush code block
            code = "\n".join(code_buffer)
            segments.append({"type": "code", "content": code})
            code_buffer = []
            in_code = False

        if heading_level > 0:
            segments.append({
                "type": "heading",
                "level": heading_level,
                "text": block["text"],
            })
        else:
            segments.append({
                "type": "text",
                "text": block["text"],
            })

    # Flush trailing code
    if in_code and code_buffer:
        segments.append({"type": "code", "content": "\n".join(code_buffer)})

    # Pass 3: build tree from segments
    root_nodes = _build_tree_from_segments(segments)

    return KnowledgeTree(
        id=str(uuid.uuid4())[:8],
        title=title,
        source_type="pdf",
        root_nodes=root_nodes,
    )


def _find_body_font(blocks: list[dict]) -> float:
    """Find the most common font size (body text)."""
    from collections import Counter

    # Round font sizes to nearest 0.5 for grouping
    rounded = [round(b["font_size"] * 2) / 2 for b in blocks if b["font_size"] > 3]
    if not rounded:
        return 12.0
    # Most frequent size is body text
    counts = Counter(rounded)
    return counts.most_common(1)[0][0]


def _detect_heading_level(font_size: float, body_size: float) -> int:
    """Return heading level (1-6) or 0 for body text."""
    if body_size <= 0:
        return 0
    ratio = font_size / body_size
    for level, threshold in HEADING_LEVELS.items():
        if ratio >= threshold:
            return level
    return 0


def _is_monospace_font(font_name: str) -> bool:
    """Check if font name suggests monospace/code."""
    return any(kw in font_name for kw in MONOSPACE_KEYWORDS)


def _infer_title(doc) -> str:
    """Try to infer title from first page's largest text."""
    page = doc[0]
    blocks = page.get_text("dict")["blocks"]
    largest_size = 0
    largest_text = ""
    for block in blocks:
        if block.get("type", 0) != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = span.get("text", "").strip()
                size = span.get("size", 0)
                if size > largest_size and len(text) > 3 and len(text) < 100:
                    largest_size = size
                    largest_text = text
    return largest_text


def _build_tree_from_segments(segments: list[dict]) -> list[KnowledgeNode]:
    """Build KnowledgeNode tree from classified segments."""
    root_nodes: list[KnowledgeNode] = []
    # Stack of (depth, node) for hierarchy tracking
    stack: list[tuple[int, KnowledgeNode]] = []

    for seg in segments:
        if seg["type"] == "heading":
            node = KnowledgeNode(
                id=str(uuid.uuid4())[:8],
                title=seg["text"],
                content_type="heading",
                text_segments=[TextSegment(text=seg["text"], heading_level=seg["level"])],
            )
            _attach_heading(stack, seg["level"], node, root_nodes)
        elif seg["type"] == "code":
            code_block = CodeBlock(language="text", code=seg["content"])
            _add_to_current_node(stack, code_block)
        elif seg["type"] == "text":
            _add_text_to_current(stack, seg["text"])

    return root_nodes


def _attach_heading(
    stack: list[tuple[int, KnowledgeNode]],
    level: int,
    node: KnowledgeNode,
    root_nodes: list[KnowledgeNode],
):
    """Attach heading node to appropriate parent."""
    # Find parent: deepest stack entry with lower depth
    for depth, parent in reversed(stack):
        if depth < level:
            parent.children.append(node)
            # Trim stack to only entries with depth < level, then push new
            stack[:] = [(d, n) for d, n in stack if d < level]
            stack.append((level, node))
            return
    # No parent found → root
    root_nodes.append(node)
    stack.clear()
    stack.append((level, node))


def _add_to_current_node(
    stack: list[tuple[int, KnowledgeNode]],
    child: CodeBlock | MathBlock,
):
    """Add a code/math block to the current heading node."""
    if stack:
        _, current = stack[-1]
        match child:
            case CodeBlock():
                current.code_blocks.append(child)
            case MathBlock():
                current.math_blocks.append(child)


def _add_text_to_current(
    stack: list[tuple[int, KnowledgeNode]],
    text: str,
):
    """Add text to the current heading node."""
    if stack:
        _, current = stack[-1]
        # Merge with existing text segment if present
        if current.text_segments:
            current.text_segments[0].text += " " + text
        else:
            current.text_segments.append(TextSegment(text=text, heading_level=0))
