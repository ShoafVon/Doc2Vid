"""Subtitle alignment using Whisper API service.

Calls the Whisper Align API service (runs in doc2vid-tts conda env).
The API service exposes POST /align which returns word-level timestamps.
"""

import requests
from pathlib import Path

from app.config import settings
from app.pipeline.types import SubtitleSegment, SubtitleWord


class SubtitleAligner:
    def __init__(self):
        self.service_url = settings.whisper_service_url

    def align(self, audio_path: Path) -> SubtitleSegment:
        """Run whisper on audio to get word-level timestamps via API."""
        with open(audio_path, "rb") as f:
            response = requests.post(
                f"{self.service_url}/align",
                files={"audio": f},
                params={"scene_id": audio_path.stem},
                timeout=300,
            )
            response.raise_for_status()

        data = response.json()
        words = [
            SubtitleWord(
                word=w["word"],
                start=w["start"],
                end=w["end"],
                confidence=w.get("confidence", 1.0),
            )
            for w in data.get("words", [])
        ]

        return SubtitleSegment(
            scene_id=data.get("scene_id", audio_path.stem),
            audio_path=str(audio_path),
            words=words,
            full_text=data.get("full_text", ""),
        )
