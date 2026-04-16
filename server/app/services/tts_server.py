"""CosyVoice TTS API Service.

Run in doc2vid-tts conda environment on GPU machine.
Exposes HTTP API for text-to-speech synthesis.

Usage:
    conda activate doc2vid-tts
    PYTHONPATH=/path/to/server:/path/to/CosyVoice/third_party/Matcha-TTS \
    python -m uvicorn app.services.tts_server:app --port 8080 --host 0.0.0.0
"""

import asyncio
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
import torch
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

# CosyVoice model dir (absolute path for the conda env)
COSYVOICE_BASE = os.environ.get(
    "COSYVOICE_DIR",
    str(Path(__file__).parent.parent.parent.parent / "vendor" / "CosyVoice"),
)
MODEL_DIR = os.environ.get(
    "COSYVOICE_MODEL",
    str(Path(COSYVOICE_BASE) / "pretrained_models" / "CosyVoice-300M-SFT"),
)
MATCHA_PATH = str(Path(COSYVOICE_BASE) / "third_party" / "Matcha-TTS")

# Voice storage directory
VOICES_DIR = Path(os.environ.get("VOICES_DIR", Path.home() / ".doc2vid" / "voices"))
VOICES_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, MATCHA_PATH)

from cosyvoice.cli.cosyvoice import AutoModel

app = FastAPI(title="CosyVoice TTS Service")

# Global model instance (lazy init)
_model: Any = None

# Lock to prevent concurrent inference calls (CosyVoice is not thread-safe)
_infer_lock = asyncio.Lock()

# Cache of registered zero-shot voices: {voice_id: VoiceInfo}
_voice_registry: dict[str, dict[str, str]] = {}


def get_model() -> Any:
    global _model
    if _model is None:
        print(f"Loading CosyVoice model from {MODEL_DIR}...")
        _model = AutoModel(model_dir=MODEL_DIR)
        print(f"Model loaded. Speakers: {_model.list_available_spks()}")
        # Reload previously registered voices
        _load_voice_registry()
    return _model


class SynthesizeRequest(BaseModel):
    text: str
    voice_id: str = "default"
    sample_rate: int = 22050


@app.get("/health")
async def health():
    try:
        m = get_model()
        return {
            "status": "ok",
            "model": "CosyVoice-300M-SFT",
            "speakers": m.list_available_spks(),
            "custom_voices": len(_voice_registry),
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}


@app.post("/synthesize")
async def synthesize(req: SynthesizeRequest) -> Response:
    """Synthesize text to WAV audio.

    If voice_id matches a registered zero-shot voice, uses zero-shot mode.
    Otherwise, uses standard SFT with the voice_id as speaker.
    """
    model = get_model()
    is_zero_shot = req.voice_id in _voice_registry

    async with _infer_lock:
        try:
            if is_zero_shot:
                # Zero-shot synthesis
                chunks = []
                for i, result in enumerate(
                    model.inference_zero_shot(
                        req.text, "", "", zero_shot_spk_id=req.voice_id, stream=False
                    )
                ):
                    audio = result["tts_speech"].squeeze().cpu().numpy()
                    chunks.append(audio)
            else:
                # Standard SFT synthesis
                # Map common voice IDs to CosyVoice speaker IDs
                spk_id = _map_voice_id(req.voice_id)
                chunks = []
                for i, result in enumerate(
                    model.inference_sft(req.text, spk_id, stream=False)
                ):
                    audio = result["tts_speech"].squeeze().cpu().numpy()
                    chunks.append(audio)

            if not chunks:
                raise HTTPException(status_code=500, detail="No audio generated")

            audio = np.concatenate(chunks)
            duration = len(audio) / req.sample_rate

            # Encode as WAV
            buf = io.BytesIO()
            sf.write(buf, audio, req.sample_rate, format="WAV")
            buf.seek(0)

            return Response(
                content=buf.read(),
                media_type="audio/wav",
                headers={
                    "X-Duration": str(duration),
                    "X-Sample-Rate": str(req.sample_rate),
                    "X-Voice-Mode": "zero_shot" if is_zero_shot else "sft",
                },
            )
        except HTTPException:
            raise
        except Exception as e:
            print(f"TTS ERROR: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc()
            raise HTTPException(status_code=500, detail=str(e))


@app.post("/voices/register")
async def register_voice(
    voice_name: str = Form(...),
    ref_text: str = Form(...),
    audio: UploadFile = File(...),
):
    """Register a new zero-shot voice.

    Upload reference audio (WAV, 3-10 seconds recommended) and its transcript.
    The model extracts speaker characteristics for voice cloning.

    Returns the voice_id for use in /synthesize requests.
    """
    model = get_model()

    # Validate voice name
    if not voice_name or len(voice_name) < 2 or len(voice_name) > 50:
        raise HTTPException(
            status_code=400,
            detail="Voice name must be 2-50 characters",
        )
    if voice_name in _voice_registry:
        raise HTTPException(
            status_code=409,
            detail=f"Voice '{voice_name}' already exists. Delete it first to re-register.",
        )

    # Save uploaded audio to temp file
    audio_content = await audio.read()
    if len(audio_content) < 1000:
        raise HTTPException(status_code=400, detail="Audio file is too small")

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(audio_content)
        tmp_path = tmp.name

    try:
        async with _infer_lock:
            # Register the voice with CosyVoice
            success = model.add_zero_shot_spk(ref_text, tmp_path, voice_name)

        if not success:
            raise HTTPException(
                status_code=500,
                detail="Failed to register voice. Check audio quality and format.",
            )

        # Save voice info to registry
        voice_info = {
            "voice_name": voice_name,
            "ref_text": ref_text,
            "audio_path": str(VOICES_DIR / f"{voice_name}.wav"),
            "registered_at": _get_timestamp(),
        }

        # Copy audio to voices dir for reference
        voice_audio_path = VOICES_DIR / f"{voice_name}.wav"
        with open(voice_audio_path, "wb") as f:
            f.write(audio_content)

        _voice_registry[voice_name] = voice_info
        _save_voice_registry()

        # Save spk2info to model dir for persistence
        model.save_spkinfo()

        return {
            "voice_id": voice_name,
            "ref_text": ref_text,
            "message": f"Voice '{voice_name}' registered successfully",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        Path(tmp_path).unlink(missing_ok=True)


@app.get("/voices/list")
async def list_voices():
    """List all registered zero-shot voices."""
    voices = []
    for vid, info in _voice_registry.items():
        voices.append({
            "voice_id": vid,
            "ref_text": info.get("ref_text", ""),
            "registered_at": info.get("registered_at", ""),
        })

    model = get_model()
    return {
        "builtin_speakers": model.list_available_spks(),
        "custom_voices": voices,
    }


@app.delete("/voices/{voice_id}")
async def delete_voice(voice_id: str):
    """Delete a registered zero-shot voice."""
    if voice_id not in _voice_registry:
        raise HTTPException(
            status_code=404,
            detail=f"Voice '{voice_id}' not found",
        )

    # Remove from registry
    del _voice_registry[voice_id]
    _save_voice_registry()

    # Remove audio file
    audio_path = VOICES_DIR / f"{voice_id}.wav"
    audio_path.unlink(missing_ok=True)

    # Note: spk2info.pt in model dir still has the embedding.
    # For full removal, would need to rebuild spk2info.pt.
    # For now, removing from registry is sufficient.

    return {"message": f"Voice '{voice_id}' deleted"}


# =============================================================================
# Internal helpers
# =============================================================================

def _map_voice_id(voice_id: str) -> str:
    """Map friendly voice IDs to CosyVoice speaker IDs."""
    mapping = {
        "default": "中文女",
        "female": "中文女",
        "male": "中文男",
        "female_en": "英文女",
        "male_en": "英文男",
    }
    return mapping.get(voice_id, voice_id)


def _load_voice_registry():
    """Load voice registry from disk."""
    registry_file = VOICES_DIR / "registry.json"
    if registry_file.exists():
        try:
            global _voice_registry
            with open(registry_file) as f:
                _voice_registry = json.load(f)
            print(f"Loaded {len(_voice_registry)} registered voices from disk")
        except Exception as e:
            print(f"Failed to load voice registry: {e}")


def _save_voice_registry():
    """Save voice registry to disk."""
    registry_file = VOICES_DIR / "registry.json"
    with open(registry_file, "w") as f:
        json.dump(_voice_registry, f, indent=2, ensure_ascii=False)


def _get_timestamp() -> str:
    """Get current timestamp as ISO string."""
    from datetime import datetime
    return datetime.now().isoformat()
