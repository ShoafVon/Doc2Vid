"""Local file storage for project intermediate states.

Each project gets its own directory:
  {storage_root}/{project_id}/
    raw/            - uploaded document
    knowledge_tree.json
    video_script.json
    audio/          - per-scene wav files
    subtitles/      - per-scene subtitle json
    scenes/         - per-scene rendered mp4
    output/         - final composed video
"""

import json
from pathlib import Path

from app.config import settings


def project_dir(project_id: str) -> Path:
    p = Path(settings.storage_root) / project_id
    p.mkdir(parents=True, exist_ok=True)
    return p


def ensure_subdirs(project_id: str) -> dict[str, Path]:
    base = project_dir(project_id)
    subs = {
        "raw": base / "raw",
        "audio": base / "audio",
        "subtitles": base / "subtitles",
        "scenes": base / "scenes",
        "output": base / "output",
    }
    for d in subs.values():
        d.mkdir(parents=True, exist_ok=True)
    return subs


def save_state(project_id: str, key: str, data: dict | list) -> Path:
    path = project_dir(project_id) / f"{key}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_state(project_id: str, key: str) -> dict | list | None:
    path = project_dir(project_id) / f"{key}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def save_pipeline_state(project_id: str, state: dict) -> Path:
    return save_state(project_id, "pipeline_state", state)


def load_pipeline_state(project_id: str) -> dict | None:
    return load_state(project_id, "pipeline_state")
