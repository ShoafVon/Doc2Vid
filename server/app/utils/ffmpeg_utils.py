"""FFmpeg helper functions.

Phase 2: implement real FFmpeg utilities for video inspection,
concatenation, subtitle generation, etc.
"""

import subprocess
from pathlib import Path


def get_video_info(video_path: Path) -> dict:
    """Get video duration, resolution, and codec info using ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(video_path),
        ],
        capture_output=True,
        text=True,
    )
    import json
    data = json.loads(result.stdout)
    video_stream = next(
        (s for s in data.get("streams", []) if s.get("codec_type") == "video"), {}
    )
    return {
        "duration": float(data.get("format", {}).get("duration", 0)),
        "width": video_stream.get("width", 0),
        "height": video_stream.get("height", 0),
        "codec": video_stream.get("codec_name", ""),
    }


def generate_srt_from_timestamps(
    words: list[dict],
    output_path: Path,
    offset: float = 0.0,
):
    """Generate SRT subtitle file from word-level timestamps."""
    with open(output_path, "w", encoding="utf-8") as f:
        index = 0
        # Group words into lines (max 8 words per line)
        chunk_size = 8
        for i in range(0, len(words), chunk_size):
            chunk = words[i:i + chunk_size]
            start = chunk[0].get("start", 0) + offset
            end = chunk[-1].get("end", 0) + offset
            text = " ".join(w.get("word", "") for w in chunk)

            index += 1
            f.write(f"{index}\n")
            f.write(f"{_format_srt_time(start)} --> {_format_srt_time(end)}\n")
            f.write(f"{text}\n\n")


def _format_srt_time(seconds: float) -> str:
    """Format seconds as SRT timestamp (HH:MM:SS,mmm)."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
