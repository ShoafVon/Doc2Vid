"""Unified document parser.

Dispatches to format-specific parsers based on file extension.
"""

import uuid
from pathlib import Path

from app.pipeline.types import KnowledgeTree
from app.utils.markdown_parser import parse_markdown


class DocumentParser:
    def parse(self, file_path: Path | str, file_type: str | None = None) -> KnowledgeTree:
        file_path = Path(file_path)
        file_type = file_type or self._detect_type(file_path)

        if file_type == "markdown":
            content = file_path.read_text(encoding="utf-8")
            return parse_markdown(content, title="")
        elif file_type == "pdf":
            from app.utils.pdf_parser import parse_pdf
            return parse_pdf(str(file_path))
        elif file_type == "pptx":
            from app.utils.pptx_parser import parse_pptx
            return parse_pptx(str(file_path))
        else:
            raise ValueError(f"Unsupported file type: {file_type}")

    def parse_text(self, content: str, title: str = "Untitled") -> KnowledgeTree:
        """Parse raw markdown text without a file."""
        return parse_markdown(content, title=title)

    @staticmethod
    def _detect_type(file_path: Path) -> str:
        suffix = file_path.suffix.lower()
        mapping = {
            ".md": "markdown",
            ".markdown": "markdown",
            ".pdf": "pdf",
            ".pptx": "pptx",
        }
        return mapping.get(suffix, "markdown")
