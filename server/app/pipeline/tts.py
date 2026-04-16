"""TTS engine with pluggable backends (CosyVoice / Fish Speech).

Calls the CosyVoice TTS API service (runs in doc2vid-tts conda env).
The API service exposes POST /synthesize which returns WAV audio.
"""

import httpx
from pathlib import Path

from app.config import settings
from app.pipeline.types import AudioSegment, VideoScript


class TTSEngine:

    def __init__(self, provider: str = "cosyvoice"):
        self.provider = provider
        self.service_url = settings.tts_service_url

    async def synthesize(
        self, script: VideoScript, voice_id: str = "default"
    ) -> list[AudioSegment]:
        """Generate audio for each scene's narration text via TTS API."""
        segments = []
        for scene in script.scenes:
            output_path = Path(f"/tmp/doc2vid_audio/{scene.id}.wav")
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Call TTS API service
            async with httpx.AsyncClient(timeout=300.0) as client:
                response = await client.post(
                    f"{self.service_url}/synthesize",
                    json={"text": scene.narration, "voice_id": voice_id},
                )
                response.raise_for_status()

                # Save WAV response to disk
                with open(output_path, "wb") as f:
                    f.write(response.content)

                # Get duration from header or estimate
                duration = float(response.headers.get("X-Duration", 1.0))

            segments.append(
                AudioSegment(
                    scene_id=scene.id,
                    audio_path=str(output_path),
                    duration=duration,
                    voice_id=voice_id,
                )
            )
        return segments
