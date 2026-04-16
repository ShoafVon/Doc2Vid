"""Pipeline trigger, status, and intermediate output endpoints."""

import uuid

from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel

from app.core import storage
from app.pipeline.parser import DocumentParser
from app.pipeline.script_gen import ScriptGenerator

router = APIRouter()


class PipelineRunRequest(BaseModel):
    """Request to start a pipeline run."""

    file_path: str | None = None  # path to uploaded document
    stage: str = "full"  # "full" or a specific stage name


class PipelineStatus(BaseModel):
    project_id: str
    current_stage: str | None = None
    progress: float = 0.0
    status: str = "pending"
    error: str | None = None


@router.post("/run")
async def run_pipeline(project_id: str, request: PipelineRunRequest):
    """Trigger the full pipeline asynchronously via Celery chain."""
    if request.stage == "full":
        from celery import chain
        from app.workers.tasks import (
            task_parse, task_generate_script, task_synthesize,
            task_align, task_render, task_compose
        )

        pipeline_chain = (
            task_parse.s(project_id, request.file_path)
            | task_generate_script.s()
            | task_synthesize.s()
            | task_align.s()
            | task_render.s()
            | task_compose.s()
        )
        result = pipeline_chain.apply_async()
        storage.save_pipeline_state(project_id, {
            "project_id": project_id,
            "current_stage": "queued",
            "progress": 0.0,
            "status": "running",
            "chain_id": result.id,
        })
        return {"project_id": project_id, "status": "running", "chain_id": result.id}
    else:
        # Single stage: run synchronously (keep it simple)
        state = _run_single_stage(project_id, request.stage)
        return PipelineStatus(**state)


@router.get("/status/{project_id}")
async def get_status(project_id: str):
    """Get current pipeline status."""
    state = storage.load_pipeline_state(project_id) or {}

    # Check Celery chain status if available
    chain_id = state.get("chain_id")
    if chain_id and state.get("status") == "running":
        from app.core.celery_app import celery_app
        result = celery_app.AsyncResult(chain_id)
        if result.failed():
            state["status"] = "failed"
            state["error"] = str(result.result)
            storage.save_pipeline_state(project_id, state)
        elif result.successful():
            state["status"] = "completed"
            state["progress"] = 100.0
            state["current_stage"] = "compose"
            storage.save_pipeline_state(project_id, state)

    if not state:
        raise HTTPException(status_code=404, detail="No pipeline state found")
    return state


@router.get("/output/{project_id}/{stage}")
async def get_stage_output(project_id: str, stage: str):
    """Get intermediate output for a given stage (e.g., for editing)."""
    data = storage.load_state(project_id, stage)
    if data is None:
        raise HTTPException(status_code=404, detail=f"No output for stage: {stage}")
    return data


@router.put("/output/{project_id}/{stage}")
async def update_stage_output(project_id: str, stage: str, data: dict):
    """Update intermediate output (e.g., edit the VideoScript before rendering)."""
    storage.save_state(project_id, stage, data)
    return {"ok": True}


@router.post("/upload/{project_id}")
async def upload_document(project_id: str, file: UploadFile):
    """Upload a document file for parsing."""
    import shutil

    subs = storage.ensure_subdirs(project_id)
    raw_path = subs["raw"] / file.filename
    with open(raw_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    # Auto-parse after upload
    parser = DocumentParser()
    tree = parser.parse(raw_path)
    storage.save_state(project_id, "knowledge_tree", tree.model_dump())

    return {"tree_id": tree.id, "node_count": len(tree.flatten())}


def _run_single_stage(project_id: str, stage_name: str) -> dict:
    """Run a single pipeline stage synchronously."""
    import asyncio
    from app.pipeline.compositor import VideoCompositor
    from app.pipeline.renderer import VideoRenderer
    from app.pipeline.tts import TTSEngine
    from app.pipeline.types import (
        AudioSegment,
        KnowledgeTree,
        RenderedVideo,
        SceneVideo,
        SubtitleSegment,
        VideoScript,
    )

    def run_async(coro):
        """Run async code safely, handling nested event loops."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(coro)
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(asyncio.run, coro)
            return future.result()

    state = {
        "project_id": project_id,
        "current_stage": stage_name,
        "progress": 0.0,
        "status": "running",
        "error": None,
    }

    try:
        if stage_name == "parse":
            tree_data = storage.load_state(project_id, "knowledge_tree")
            if tree_data is None:
                raise ValueError("No knowledge_tree found. Upload document first.")
            state["progress"] = 10.0

        elif stage_name == "generate_script":
            tree_data = storage.load_state(project_id, "knowledge_tree")
            tree = KnowledgeTree.model_validate(tree_data)
            gen = ScriptGenerator()
            script = run_async(gen.generate(tree))
            storage.save_state(project_id, "video_script", script.model_dump())
            state["progress"] = 30.0

        elif stage_name == "synthesize":
            script_data = storage.load_state(project_id, "video_script")
            script = VideoScript.model_validate(script_data)
            tts = TTSEngine()
            audio_segments = run_async(tts.synthesize(script))
            storage.save_state(project_id, "audio_segments", [s.model_dump() for s in audio_segments])
            state["progress"] = 50.0

        elif stage_name == "align":
            audio_data = storage.load_state(project_id, "audio_segments")
            audio_segments = [AudioSegment.model_validate(a) for a in audio_data]
            from app.pipeline.subtitle import SubtitleAligner
            from pathlib import Path
            aligner = SubtitleAligner()
            subtitles = []
            for seg in audio_segments:
                sub = aligner.align(Path(seg.audio_path))
                subtitles.append(sub)
            storage.save_state(project_id, "subtitles", [s.model_dump() for s in subtitles])
            state["progress"] = 60.0

        elif stage_name == "render":
            script_data = storage.load_state(project_id, "video_script")
            script = VideoScript.model_validate(script_data)
            audio_data = storage.load_state(project_id, "audio_segments")
            audio_segments = [AudioSegment.model_validate(a) for a in audio_data]
            sub_data = storage.load_state(project_id, "subtitles")
            subtitles = [SubtitleSegment.model_validate(s) for s in sub_data] if sub_data else []

            output_dir = storage.project_dir(project_id) / "scenes"
            renderer = VideoRenderer()
            scene_videos = renderer.render_scenes(script, audio_segments, subtitles, output_dir)
            storage.save_state(project_id, "scene_videos", [v.model_dump() for v in scene_videos])
            state["progress"] = 80.0

        elif stage_name == "compose":
            video_data = storage.load_state(project_id, "scene_videos")
            scene_videos = [SceneVideo.model_validate(v) for v in video_data]
            sub_data = storage.load_state(project_id, "subtitles")
            subtitles = [SubtitleSegment.model_validate(s) for s in sub_data] if sub_data else []

            output_path = storage.project_dir(project_id) / "output" / "final.mp4"
            compositor = VideoCompositor()
            result = compositor.compose(scene_videos, subtitles, output_path)
            storage.save_state(project_id, "rendered_video", result.model_dump())
            state["progress"] = 100.0
            state["status"] = "completed"

    except Exception as e:
        state["status"] = "failed"
        import traceback
        state["error"] = traceback.format_exc()

    storage.save_pipeline_state(project_id, state)
    return state
