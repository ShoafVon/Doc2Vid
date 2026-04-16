"""Markdown-specific parser.

Walks through markdown lines and builds a KnowledgeTree.
Heading levels determine tree depth. Code blocks, math, and images
become child nodes of the current heading.
"""

import uuid

from app.pipeline.types import (
    CodeBlock,
    ImageRef,
    KnowledgeNode,
    KnowledgeTree,
    MathBlock,
    TextSegment,
)


def parse_markdown(content: str, title: str = "") -> KnowledgeTree:
    lines = content.split("\n")
    root_nodes: list[KnowledgeNode] = []
    # Stack of (depth, node) to track current heading hierarchy
    stack: list[tuple[int, KnowledgeNode]] = []
    tree_title = title

    in_code_block = False
    code_buffer: list[str] = []
    code_language = "text"

    i = 0
    while i < len(lines):
        line = lines[i]

        # Handle code blocks
        if line.strip().startswith("```"):
            if not in_code_block:
                in_code_block = True
                code_language = line.strip()[3:].strip() or "text"
                code_buffer = []
            else:
                in_code_block = False
                code = "\n".join(code_buffer)
                node = CodeBlock(language=code_language, code=code)
                _add_to_current(stack, node)
                code_buffer = []
            i += 1
            continue

        if in_code_block:
            code_buffer.append(line)
            i += 1
            continue

        # Heading
        heading_match = _match_heading(line)
        if heading_match:
            level, text = heading_match
            # First H1 becomes the tree title
            if level == 1 and not tree_title:
                tree_title = text
            node = KnowledgeNode(
                id=str(uuid.uuid4())[:8],
                title=text,
                content_type="heading",
                text_segments=[TextSegment(text=text, heading_level=level)],
            )
            parent = _attach_node(stack, level, node)
            # Only add to root if node IS the parent (i.e., no suitable parent in stack)
            if parent is node:
                root_nodes.append(node)
            stack = [(level, node)] + [(d, n) for d, n in stack if d < level]
            i += 1
            continue

        # Inline math $$...$$
        if line.strip().startswith("$$") and line.strip().endswith("$$") and len(line.strip()) > 2:
            latex = line.strip()[2:-2].strip()
            node = MathBlock(latex=latex, inline=False)
            _add_node_to_current(stack, node)
            i += 1
            continue

        # Block math $$
        if line.strip().startswith("$$"):
            latex_lines = []
            i += 1
            while i < len(lines) and "$$" not in lines[i]:
                latex_lines.append(lines[i])
                i += 1
            latex = "\n".join(latex_lines).strip()
            node = MathBlock(latex=latex, inline=False)
            _add_node_to_current(stack, node)
            i += 1
            continue

        # Image
        img_match = _match_image(line)
        if img_match:
            alt_text, url = img_match
            node = ImageRef(url=url, alt_text=alt_text)
            _add_node_to_current(stack, node)
            i += 1
            continue

        # List item
        list_match = _match_list(line)
        if list_match:
            text = list_match
            _add_text_to_current(stack, text, heading_level=0)
            i += 1
            continue

        # Regular text
        stripped = line.strip()
        if stripped:
            _add_text_to_current(stack, stripped, heading_level=0)
        i += 1

    # Flatten text segments: merge consecutive text segments in each node
    _merge_text_segments(root_nodes)

    return KnowledgeTree(
        id=str(uuid.uuid4())[:8],
        title=tree_title or "Untitled",
        source_type="markdown",
        root_nodes=root_nodes,
    )


def _match_heading(line: str) -> tuple[int, str] | None:
    for level in range(6, 0, -1):
        prefix = "#" * level
        if line.startswith(prefix + " ") or line == prefix:
            text = line[len(prefix):].strip()
            return level, text
    return None


def _match_image(line: str) -> tuple[str, str] | None:
    import re
    match = re.search(r"!\[([^\]]*)\]\(([^)]+)\)", line)
    if match:
        return match.group(1), match.group(2)
    return None


def _match_list(line: str) -> str | None:
    stripped = line.strip()
    if stripped.startswith("- ") or stripped.startswith("* "):
        return stripped[2:]
    if stripped.startswith("+ "):
        return stripped[2:]
    num_match = __import__("re").search(r"^\d+\.\s+(.*)", stripped)
    if num_match:
        return num_match.group(1)
    return None


def _attach_node(
    stack: list[tuple[int, KnowledgeNode]],
    level: int,
    node: KnowledgeNode,
) -> KnowledgeNode:
    """Attach node as child of the deepest stack entry with lower depth,
    or return as root if no such entry."""
    for depth, parent in reversed(stack):
        if depth < level:
            parent.children.append(node)
            return parent
    return node


def _add_to_current(
    stack: list[tuple[int, KnowledgeNode]],
    node: CodeBlock | MathBlock | ImageRef,
):
    if stack:
        _, current = stack[0]
        _add_node_to_node(current, node)


def _add_node_to_current(
    stack: list[tuple[int, KnowledgeNode]],
    node: MathBlock | ImageRef,
):
    if stack:
        _, current = stack[0]
        _add_node_to_node(current, node)


def _add_node_to_node(
    node: KnowledgeNode,
    child: CodeBlock | MathBlock | ImageRef,
):
    match child:
        case CodeBlock():
            node.code_blocks.append(child)
        case MathBlock():
            node.math_blocks.append(child)
        case ImageRef():
            node.images.append(child)


def _add_text_to_current(
    stack: list[tuple[int, KnowledgeNode]],
    text: str,
    heading_level: int = 0,
):
    if stack:
        _, current = stack[0]
        current.text_segments.append(TextSegment(text=text, heading_level=heading_level))


def _merge_text_segments(nodes: list[KnowledgeNode]):
    for node in nodes:
        if node.text_segments:
            merged = " ".join(seg.text for seg in node.text_segments)
            node.text_segments = [TextSegment(text=merged, heading_level=node.text_segments[0].heading_level)]
        _merge_text_segments(node.children)
