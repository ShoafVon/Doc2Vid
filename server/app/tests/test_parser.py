"""Test the document parser and script generation."""

import json
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_markdown_parser():
    """Test that the markdown parser produces a valid KnowledgeTree."""
    from app.pipeline.parser import DocumentParser

    parser = DocumentParser()
    tree = parser.parse(FIXTURES_DIR / "sample.md")

    assert tree.id
    assert tree.title == "Python 基础入门"
    assert tree.source_type == "markdown"
    assert len(tree.root_nodes) > 0

    # Check heading structure
    headings = [n for n in tree.flatten() if n.title and n.content_type == "heading"]
    assert len(headings) >= 3

    # Check code blocks exist
    all_code = [cb for n in tree.flatten() for cb in n.code_blocks]
    assert len(all_code) > 0

    # Check math blocks exist
    all_math = [mb for n in tree.flatten() for mb in n.math_blocks]
    assert len(all_math) > 0


def test_knowledge_tree_serialization():
    """Test that KnowledgeTree can be serialized and deserialized."""
    from app.pipeline.parser import DocumentParser
    from app.pipeline.types import KnowledgeTree

    parser = DocumentParser()
    tree = parser.parse(FIXTURES_DIR / "sample.md")

    # Serialize
    data = tree.model_dump()
    json_str = json.dumps(data, ensure_ascii=False)

    # Deserialize
    restored = KnowledgeTree.model_validate(json.loads(json_str))
    assert restored.id == tree.id
    assert len(restored.flatten()) == len(tree.flatten())


def test_parser_text_input():
    """Test parsing raw markdown text."""
    from app.pipeline.parser import DocumentParser

    parser = DocumentParser()
    content = """# Hello World

## Code Example

```python
print("Hello, World!")
```

## Math

$$E = mc^2$$
"""
    tree = parser.parse_text(content, title="Test")
    assert tree.title == "Test"
    assert len(tree.root_nodes) == 1  # H1 is root
    assert len(tree.flatten()) == 3   # H1 + 2 H2 children


@pytest.mark.skip(reason="Requires LLM API key")
@pytest.mark.asyncio
async def test_script_generation():
    """Test end-to-end script generation with real LLM."""
    from app.pipeline.parser import DocumentParser
    from app.pipeline.script_gen import ScriptGenerator

    parser = DocumentParser()
    tree = parser.parse(FIXTURES_DIR / "sample.md")

    gen = ScriptGenerator()
    script = await gen.generate(tree)

    assert len(script.scenes) > 0
    for scene in script.scenes:
        assert scene.narration, f"Scene {scene.id} has no narration"
        assert scene.visual_elements, f"Scene {scene.id} has no visual elements"
