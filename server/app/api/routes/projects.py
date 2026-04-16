import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core import storage

router = APIRouter()


class ProjectCreate(BaseModel):
    title: str = "Untitled"


class ProjectInfo(BaseModel):
    id: str
    title: str


@router.post("/", response_model=ProjectInfo)
async def create_project(body: ProjectCreate):
    project_id = str(uuid.uuid4())[:8]
    subs = storage.ensure_subdirs(project_id)
    storage.save_state(project_id, "meta", {"title": body.title, "id": project_id})
    return ProjectInfo(id=project_id, title=body.title)


@router.get("/{project_id}", response_model=ProjectInfo)
async def get_project(project_id: str):
    meta = storage.load_state(project_id, "meta")
    if meta is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return ProjectInfo(**meta)


@router.get("/", response_model=list[ProjectInfo])
async def list_projects():
    """List all projects by scanning storage root."""
    import os
    from pathlib import Path

    root = Path(storage.settings.storage_root)
    projects = []
    if root.exists():
        for d in root.iterdir():
            if d.is_dir():
                meta = storage.load_state(d.name, "meta")
                if meta:
                    projects.append(ProjectInfo(**meta))
    return projects


@router.delete("/{project_id}")
async def delete_project(project_id: str):
    import shutil
    from pathlib import Path

    project_path = storage.project_dir(project_id)
    if not project_path.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    shutil.rmtree(project_path)
    return {"ok": True}
