"""Whisper Subtitle Alignment API Service.

Run in doc2vid-tts conda environment on GPU machine.
Exposes HTTP API for audio-to-subtitle alignment with word-level timestamps.

Usage:
    conda activate doc2vid-tts
    python -m uvicorn app.services.align_server:app --port 8081 --host 0.0.0.0
"""

import whisper
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel

app = FastAPI(title="Whisper Align Service")

# Global model instance (lazy init)
_model = None


def get_model() -> whisper.Whisper:
    global _model
    if _model is None:
        print("Loading Whisper large-v3 model...")
        _model = whisper.load_model("large-v3", device="cuda")
        print("Whisper model loaded.")
    return _model


class WordTimestamp(BaseModel):
    word: str
    start: float
    end: float
    confidence: float = 1.0


class AlignResponse(BaseModel):
    scene_id: str
    full_text: str
    words: list[WordTimestamp]


@app.get("/health")
async def health():
    try:
        m = get_model()
        return {"status": "ok", "model": "whisper-large-v3", "device": str(m.device)}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@app.post("/align", response_model=AlignResponse)
async def align_audio(audio: UploadFile = File(...), scene_id: str = ""):
    """Align audio to get word-level timestamps.

    Upload a WAV file, return word-level timestamps and full text.
    """
    model = get_model()

    if not scene_id:
        scene_id = audio.filename or "unknown"

    try:
        # Read uploaded audio to bytes
        audio_bytes = await audio.read()

        # Whisper can load from file-like or we save to temp
        import tempfile
        from pathlib import Path

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        # Transcribe with word-level timestamps
        result = model.transcribe(tmp_path, word_timestamps=True, language="zh")

        # Clean up temp file
        Path(tmp_path).unlink(missing_ok=True)

        # Build word list
        words = []
        full_text = result.get("text", "").strip()
        segments = result.get("segments", [])
        for seg in segments:
            for w in seg.get("words", []):
                words.append(
                    WordTimestamp(
                        word=w.get("word", "").strip(),
                        start=w.get("start", 0.0),
                        end=w.get("end", 0.0),
                        confidence=w.get("confidence", 1.0),
                    )
                )

        return AlignResponse(
            scene_id=scene_id,
            full_text=full_text,
            words=words,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Whisper alignment failed: {str(e)}")
