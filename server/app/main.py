import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import pipeline, projects
from app.config import settings
from app.core import storage

app = FastAPI(title="Doc2Vid", version="0.1.0")

app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
app.include_router(pipeline.router, prefix="/api/pipeline", tags=["pipeline"])


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}


@app.get("/api/projects/{project_id}/video")
async def get_project_video(project_id: str):
    """Stream the final video file for a project."""
    output_dir = storage.project_dir(project_id) / "output"
    # Find the first mp4 file in the output directory
    if output_dir.exists():
        for f in output_dir.glob("*.mp4"):
            return FileResponse(
                str(f),
                media_type="video/mp4",
                filename=f"doc2vid_{project_id}.mp4",
            )
    # Fallback: try rendered_video.json for the path
    rendered = storage.load_state(project_id, "rendered_video")
    if rendered and rendered.get("video_path"):
        path = Path(rendered["video_path"])
        if path.exists():
            return FileResponse(
                str(path),
                media_type="video/mp4",
                filename=f"doc2vid_{project_id}.mp4",
            )
    return {"error": "Video not found"}


# Serve the React SPA (production build)
web_dist = Path(__file__).parent / "web" / "dist"
if web_dist.exists():
    app.mount(
        "/",
        StaticFiles(directory=str(web_dist), html=True),
        name="web",
    )
