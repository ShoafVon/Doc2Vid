"""Celery task definitions for the Doc2Vid pipeline.

Each stage is a separate Celery task that reads/writes JSON to disk,
making stages independently testable and allowing client inspection
between stages.

Tasks return project_id for chain passthrough — actual data flows through storage.
"""

from app.core.celery_app import celery_app
from app.core import storage


def _serialize_model(model) -> dict:
    """Serialize a Pydantic model to JSON-serializable dict."""
    from datetime import datetime

    data = model.model_dump()
    for key, value in data.items():
        if isinstance(value, datetime):
            data[key] = value.isoformat()
    return data


@celery_app.task(bind=True, name="pipeline.parse")
def task_parse(self, project_id: str, file_path: str | None = None) -> str:
    """Parse document → KnowledgeTree."""
    self.update_state(state="PROGRESS", meta={"stage": "parse", "progress": 10})
    from pathlib import Path
    from app.pipeline.parser import DocumentParser
    from app.pipeline.types import KnowledgeTree

    # If no file_path provided, look for uploaded file in storage
    if file_path is None:
        raw_dir = storage.project_dir(project_id) / "raw"
        if raw_dir.exists():
            candidates = list(raw_dir.glob("*.md")) + list(raw_dir.glob("*.pdf")) + list(raw_dir.glob("*.pptx"))
            if candidates:
                file_path = str(candidates[-1])  # latest uploaded
            else:
                raise FileNotFoundError(f"No document found in {raw_dir}")
        else:
            raise FileNotFoundError(f"No raw directory for project {project_id}")

    parser = DocumentParser()
    tree = parser.parse(file_path)
    storage.save_state(project_id, "knowledge_tree", tree.model_dump())
    storage.save_pipeline_state(project_id, {
        "project_id": project_id,
        "current_stage": "parse",
        "progress": 10,
        "status": "running",
    })
    return project_id


@celery_app.task(bind=True, name="pipeline.generate_script")
def task_generate_script(self, project_id: str) -> str:
    """KnowledgeTree → VideoScript (LLM API call)."""
    import asyncio
    from app.pipeline.script_gen import ScriptGenerator
    from app.pipeline.types import KnowledgeTree

    self.update_state(state="PROGRESS", meta={"stage": "generate_script", "progress": 30})
    tree_data = storage.load_state(project_id, "knowledge_tree")
    tree = KnowledgeTree.model_validate(tree_data)

    gen = ScriptGenerator()
    script = asyncio.run(gen.generate(tree))

    storage.save_state(project_id, "video_script", script.model_dump())
    storage.save_pipeline_state(project_id, {
        "project_id": project_id,
        "current_stage": "generate_script",
        "progress": 30,
        "status": "running",
    })
    return project_id


@celery_app.task(bind=True, name="pipeline.synthesize")
def task_synthesize(self, project_id: str) -> str:
    """VideoScript → AudioSegments (TTS)."""
    import asyncio
    from app.pipeline.tts import TTSEngine
    from app.pipeline.types import VideoScript

    self.update_state(state="PROGRESS", meta={"stage": "synthesize", "progress": 50})
    script_data = storage.load_state(project_id, "video_script")
    script = VideoScript.model_validate(script_data)

    tts = TTSEngine()
    segments = asyncio.run(tts.synthesize(script))

    storage.save_state(project_id, "audio_segments", [s.model_dump() for s in segments])
    storage.save_pipeline_state(project_id, {
        "project_id": project_id,
        "current_stage": "synthesize",
        "progress": 50,
        "status": "running",
    })
    return project_id


@celery_app.task(bind=True, name="pipeline.align")
def task_align(self, project_id: str) -> str:
    """Audio → SubtitleSegments (Whisper)."""
    from app.pipeline.subtitle import SubtitleAligner
    from app.pipeline.types import AudioSegment
    from pathlib import Path

    self.update_state(state="PROGRESS", meta={"stage": "align", "progress": 60})
    audio_data = storage.load_state(project_id, "audio_segments")
    audio_segments = [AudioSegment.model_validate(a) for a in audio_data]

    aligner = SubtitleAligner()
    subtitles = []
    for seg in audio_segments:
        sub = aligner.align(Path(seg.audio_path))
        subtitles.append(sub)

    storage.save_state(project_id, "subtitles", [s.model_dump() for s in subtitles])
    storage.save_pipeline_state(project_id, {
        "project_id": project_id,
        "current_stage": "align",
        "progress": 60,
        "status": "running",
    })
    return project_id


@celery_app.task(bind=True, name="pipeline.render")
def task_render(self, project_id: str) -> str:
    """VideoScript + Audio + Subtitles → SceneVideos (Manim)."""
    from app.pipeline.renderer import VideoRenderer
    from app.pipeline.types import AudioSegment, SubtitleSegment, VideoScript

    self.update_state(state="PROGRESS", meta={"stage": "render", "progress": 80})
    script_data = storage.load_state(project_id, "video_script")
    script = VideoScript.model_validate(script_data)

    audio_data = storage.load_state(project_id, "audio_segments")
    audio_segments = [AudioSegment.model_validate(a) for a in audio_data]

    sub_data = storage.load_state(project_id, "subtitles")
    subtitles = [SubtitleSegment.model_validate(s) for s in sub_data] if sub_data else []

    output_dir = storage.project_dir(project_id) / "scenes"
    renderer = VideoRenderer()
    videos = renderer.render_scenes(script, audio_segments, subtitles, output_dir)

    storage.save_state(project_id, "scene_videos", [v.model_dump() for v in videos])
    storage.save_pipeline_state(project_id, {
        "project_id": project_id,
        "current_stage": "render",
        "progress": 80,
        "status": "running",
    })
    return project_id


@celery_app.task(bind=True, name="pipeline.compose")
def task_compose(self, project_id: str) -> str:
    """SceneVideos + Subtitles → RenderedVideo (FFmpeg)."""
    from app.pipeline.compositor import VideoCompositor
    from app.pipeline.types import RenderedVideo, SceneVideo, SubtitleSegment

    self.update_state(state="PROGRESS", meta={"stage": "compose", "progress": 95})
    video_data = storage.load_state(project_id, "scene_videos")
    scene_videos = [SceneVideo.model_validate(v) for v in video_data]

    sub_data = storage.load_state(project_id, "subtitles")
    subtitles = [SubtitleSegment.model_validate(s) for s in sub_data] if sub_data else []

    output_path = storage.project_dir(project_id) / "output" / "final.mp4"
    compositor = VideoCompositor()
    result = compositor.compose(scene_videos, subtitles, output_path)

    storage.save_state(project_id, "rendered_video", _serialize_model(result))
    storage.save_pipeline_state(project_id, {
        "project_id": project_id,
        "current_stage": "compose",
        "progress": 100,
        "status": "completed",
    })
    return project_id
