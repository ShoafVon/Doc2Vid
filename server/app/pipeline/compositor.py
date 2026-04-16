"""FFmpeg compositor - stitches scene videos into final output.

Uses FFmpeg concat demuxer to join scenes, then burns subtitles
and merges audio.
"""

import subprocess
from pathlib import Path

from app.pipeline.types import (
    RenderedVideo,
    SceneVideo,
    SubtitleSegment,
    SubtitleWord,
)
from app.utils.ffmpeg_utils import generate_srt_from_timestamps, get_video_info


class VideoCompositor:
    def compose(
        self,
        scene_videos: list[SceneVideo],
        subtitles: list[SubtitleSegment] | None = None,
        output_path: Path | None = None,
    ) -> RenderedVideo:
        """Concatenate scene videos, burn subtitles, produce final MP4."""
        if output_path is None:
            output_path = Path("/tmp/doc2vid_output/final.mp4")
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if not scene_videos:
            raise ValueError("No scene videos to compose")

        # Step 1: Concatenate all scene videos
        concat_list = output_path.parent / "concat_list.txt"
        with open(concat_list, "w") as f:
            for sv in scene_videos:
                f.write(f"file '{sv.video_path}'\n")

        concatenated = output_path.parent / "concatenated.mp4"
        result = subprocess.run(
            [
                "ffmpeg", "-y",
                "-f", "concat", "-safe", "0",
                "-i", str(concat_list),
                "-c", "copy",
                str(concatenated),
            ],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            print(f"FFmpeg concat warning: {result.stderr[:500]}")

        # Step 2: Get video info
        info = get_video_info(concatenated)

        # Step 3: Generate SRT from subtitles
        srt_path = None
        if subtitles:
            all_words: list[dict] = []
            for sub in subtitles:
                for word in sub.words:
                    all_words.append({
                        "word": word.word,
                        "start": word.start,
                        "end": word.end,
                    })

            if all_words:
                srt_path = output_path.parent / "subtitles.srt"
                generate_srt_from_timestamps(all_words, srt_path)

        # Step 4: Final output (with optional subtitle burn)
        if srt_path and srt_path.exists():
            # Burn subtitles into video
            srt_escaped = str(srt_path).replace(":", "\\:")
            result = subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-i", str(concatenated),
                    "-vf", f"subtitles={srt_escaped}",
                    "-c:a", "copy",
                    str(output_path),
                ],
                capture_output=True, text=True, timeout=300,
            )
            if result.returncode != 0:
                print(f"FFmpeg subtitle burn warning: {result.stderr[:500]}")
                # Fall back to no subtitles
                concatenated.rename(output_path) if concatenated.exists() else None
        else:
            # Just copy concatenated
            if concatenated.exists():
                concatenated.rename(output_path)

        # Cleanup
        concat_list.unlink(missing_ok=True)
        concatenated.unlink(missing_ok=True)

        file_size = output_path.stat().st_size if output_path.exists() else 0

        return RenderedVideo(
            project_id="",
            video_path=str(output_path),
            duration=info.get("duration", 0),
            resolution=(info.get("width", 1280), info.get("height", 720)),
            file_size=file_size,
            subtitle_file=str(srt_path) if srt_path and srt_path.exists() else None,
        )
