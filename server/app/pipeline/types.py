"""Shared Pydantic models for inter-pipeline data contracts.

Every pipeline stage reads and writes these models as JSON to disk,
making each stage independently testable and editable.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# =============================================================================
# Stage 1: Document Parsing → KnowledgeTree
# =============================================================================


class CodeBlock(BaseModel):
    language: str = "text"
    code: str
    line_start: int = 0
    line_end: int = 0
    file_path: str | None = None


class ImageRef(BaseModel):
    url: str | None = None
    alt_text: str = ""
    base64: str | None = None


class MathBlock(BaseModel):
    latex: str
    inline: bool = False


class TextSegment(BaseModel):
    text: str
    heading_level: int = Field(ge=0, le=6, default=0)  # 0=body, 1-6=heading


class KnowledgeNode(BaseModel):
    """One node in the knowledge tree (heading + children)."""

    id: str
    title: str = ""
    content_type: Literal["heading", "code", "text", "image", "math", "list"] = "text"
    text_segments: list[TextSegment] = []
    code_blocks: list[CodeBlock] = []
    images: list[ImageRef] = []
    math_blocks: list[MathBlock] = []
    children: list["KnowledgeNode"] = []
    metadata: dict = {}


class KnowledgeTree(BaseModel):
    """Root of the parsed document structure."""

    id: str
    title: str
    source_type: Literal["markdown", "pdf", "pptx"] = "markdown"
    root_nodes: list[KnowledgeNode] = []
    metadata: dict = {}

    def flatten(self) -> list[KnowledgeNode]:
        """Return all nodes in DFS order."""

        def _walk(nodes: list[KnowledgeNode], result: list[KnowledgeNode]):
            for node in nodes:
                result.append(node)
                _walk(node.children, result)

        result: list[KnowledgeNode] = []
        _walk(self.root_nodes, result)
        return result


# =============================================================================
# Stage 2: LLM Script Generation → VideoScript
# =============================================================================


class VisualElement(BaseModel):
    """What to show on screen during a scene."""

    element_type: str = "text"
    content: str = ""
    highlight_lines: list[int] = []
    position: str = "center"
    animation: str = "fade_in"
    duration_hint: float = Field(ge=0, default=0.0)


class ScriptScene(BaseModel):
    """One video scene, ~15-60 seconds of narration."""

    id: str
    title: str = ""
    narration: str = ""
    visual_elements: list[VisualElement] = []
    estimated_duration: float = Field(ge=0, default=15.0)
    source_node_ids: list[str] = []
    transition: str = "fade"


class VideoScript(BaseModel):
    """Complete video script."""

    id: str
    project_id: str = ""
    title: str = ""
    scenes: list[ScriptScene] = []
    total_estimated_duration: float = 0.0
    language: str = "zh"
    metadata: dict = {}


# =============================================================================
# Stage 3: TTS → AudioSegment
# =============================================================================


class AudioSegment(BaseModel):
    scene_id: str
    audio_path: str = ""
    duration: float = 0.0
    sample_rate: int = 24000
    voice_id: str = "default"


# =============================================================================
# Stage 4: Whisper Alignment → SubtitleSegment
# =============================================================================


class SubtitleWord(BaseModel):
    word: str
    start: float = 0.0
    end: float = 0.0
    confidence: float = 1.0


class SubtitleSegment(BaseModel):
    scene_id: str
    audio_path: str = ""
    words: list[SubtitleWord] = []
    full_text: str = ""


# =============================================================================
# Stage 5: Manim Rendering → SceneVideo
# =============================================================================


class SceneVideo(BaseModel):
    scene_id: str
    video_path: str = ""
    duration: float = 0.0
    resolution: tuple[int, int] = (1920, 1080)


# =============================================================================
# Final Output
# =============================================================================


class RenderedVideo(BaseModel):
    project_id: str = ""
    video_path: str = ""
    duration: float = 0.0
    resolution: tuple[int, int] = (1920, 1080)
    file_size: int = 0
    subtitle_file: str | None = None
    created_at: datetime = Field(default_factory=datetime.now)


# =============================================================================
# Pipeline Status
# =============================================================================

PipelineStage = Literal[
    "parse", "generate_script", "synthesize", "align", "render", "compose"
]


class PipelineState(BaseModel):
    project_id: str
    current_stage: PipelineStage | None = None
    progress: float = Field(ge=0, le=100, default=0.0)
    status: Literal["pending", "running", "completed", "failed"] = "pending"
    error: str | None = None
    stage_outputs: dict[str, dict] = {}
    started_at: datetime | None = None
    completed_at: datetime | None = None
