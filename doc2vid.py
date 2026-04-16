"""Doc2Vid CLI - end-to-end tutorial to video conversion.

Usage:
    python doc2vid.py input.md --output video.mp4
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

# Ensure server/app is on path
sys.path.insert(0, str(Path(__file__).parent / "server"))

from app.pipeline.compositor import VideoCompositor
from app.pipeline.parser import DocumentParser
from app.pipeline.renderer import VideoRenderer
from app.pipeline.script_gen import ScriptGenerator
from app.pipeline.tts import TTSEngine
from app.pipeline.types import AudioSegment, SceneVideo, VideoScript


def main():
    parser = argparse.ArgumentParser(
        description="Doc2Vid - Convert tutorial documents to video"
    )
    parser.add_argument("input", type=str, help="Input Markdown file")
    parser.add_argument(
        "--output", "-o",
        type=str,
        default="output.mp4",
        help="Output video file (default: output.mp4)",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Override total video duration in seconds",
    )
    parser.add_argument(
        "--scale",
        type=float,
        default=1.0,
        help="Scale factor for scene durations (default: 1.0)",
    )
    parser.add_argument(
        "--save-script",
        type=str,
        default=None,
        help="Save the generated VideoScript JSON to this file",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=1280,
        help="Video width (default: 1280)",
    )
    parser.add_argument(
        "--height",
        type=int,
        default=720,
        help="Video height (default: 720)",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=30,
        help="Video FPS (default: 30)",
    )
    parser.add_argument(
        "--voice-id",
        type=str,
        default="default",
        help="Voice ID to use for TTS (default: default)",
    )

    args = parser.parse_args()
    input_path = Path(args.input)
    output_path = Path(args.output)

    if not input_path.exists():
        print(f"Error: Input file not found: {input_path}")
        sys.exit(1)

    print(f"Doc2Vid: {input_path} -> {output_path}")
    print("=" * 60)

    t_start = time.time()

    # Stage 1: Parse document
    print("\n[1/5] Parsing document...")
    doc_parser = DocumentParser()
    tree = doc_parser.parse(input_path)
    print(f"  Title: {tree.title}")
    print(f"  Nodes: {len(tree.flatten())}")

    # Stage 2: Generate script
    print("\n[2/5] Generating video script via LLM...")
    script_gen = ScriptGenerator()
    script = asyncio.run(script_gen.generate(tree))
    print(f"  Scenes: {len(script.scenes)}")
    print(f"  Total duration: {script.total_estimated_duration:.0f}s")

    # Apply duration scaling
    if args.scale != 1.0:
        for scene in script.scenes:
            scene.estimated_duration *= args.scale
        script.total_estimated_duration = sum(s.estimated_duration for s in script.scenes)
        print(f"  Scaled duration: {script.total_estimated_duration:.0f}s (x{args.scale})")

    if args.duration:
        ratio = args.duration / script.total_estimated_duration if script.total_estimated_duration > 0 else 1
        for scene in script.scenes:
            scene.estimated_duration *= ratio
        script.total_estimated_duration = args.duration
        print(f"  Fixed duration: {args.duration}s")

    # Save script if requested
    if args.save_script:
        Path(args.save_script).write_text(
            json.dumps(script.model_dump(), ensure_ascii=False, indent=2)
        )
        print(f"  Script saved to: {args.save_script}")

    # Stage 3: Generate audio (stub - silence)
    print("\n[3/5] Generating audio...")
    tts = TTSEngine()
    audio_segments = asyncio.run(tts.synthesize(script, voice_id=args.voice_id))
    print(f"  Audio segments: {len(audio_segments)}")

    # Stage 4: Render scenes
    print("\n[4/5] Rendering scenes...")
    output_dir = output_path.parent / "scenes"
    renderer = VideoRenderer(width=args.width, height=args.height, fps=args.fps)
    scene_videos = renderer.render_scenes(script, audio_segments, output_dir=output_dir)
    print(f"  Rendered: {len(scene_videos)} scenes")

    # Stage 5: Compose final video
    print("\n[5/5] Composing final video...")
    compositor = VideoCompositor()
    result = compositor.compose(scene_videos, output_path=output_path)
    print(f"  Output: {result.video_path}")
    print(f"  Duration: {result.duration:.1f}s")
    print(f"  Resolution: {result.resolution[0]}x{result.resolution[1]}")
    print(f"  File size: {result.file_size / 1024 / 1024:.1f} MB")

    t_total = time.time() - t_start
    print(f"\n{'=' * 60}")
    print(f"Done in {t_total:.1f}s")
    print(f"Video: {output_path}")


if __name__ == "__main__":
    main()
