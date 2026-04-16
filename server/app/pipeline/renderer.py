"""MoviePy-based video renderer.

Generates video scenes from a VideoScript using Pillow for frame rendering
and MoviePy for compositing. This works on the current machine without
Manim. On the 4090/A800, we'll switch to Manim for better educational
animations.

Scene rendering approach:
- Each scene is rendered as a series of frames using Pillow (PIL)
- Frames are assembled into a video clip using MoviePy
- Code scenes show code with syntax highlighting
- Text scenes show bullet points with fade-in
- Formula scenes render LaTeX as images
"""

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from moviepy import VideoClip

from app.config import settings
from app.pipeline.types import (
    AudioSegment,
    SceneVideo,
    ScriptScene,
    SubtitleSegment,
    VideoScript,
)

# =============================================================================
# Constants
# =============================================================================

WIDTH = 1280
HEIGHT = 720
FPS = 30
BG_COLOR = (15, 15, 25)  # dark blue-black
TEXT_COLOR = (240, 240, 240)
ACCENT_COLOR = (100, 180, 255)
CODE_BG = (30, 30, 40)
CODE_HIGHLIGHT = (255, 200, 50, 80)  # yellow with alpha

# Color scheme for code syntax
KEYWORD_COLOR = (200, 120, 255)  # purple
STRING_COLOR = (150, 220, 120)   # green
COMMENT_COLOR = (120, 120, 120)  # gray
NUMBER_COLOR = (255, 180, 100)   # orange
FUNC_COLOR = (100, 200, 255)     # blue


class VideoRenderer:
    def __init__(self, width: int = WIDTH, height: int = HEIGHT, fps: int = FPS, backend: str = "auto"):
        self.width = width
        self.height = height
        self.fps = fps
        self.backend = backend  # "auto" | "manim" | "moviepy"

    def render_scenes(
        self,
        script: VideoScript,
        audio_segments: list[AudioSegment] | None = None,
        subtitles: list[SubtitleSegment] | None = None,
        output_dir: Path | None = None,
    ) -> list[SceneVideo]:
        """Render each scene as a video file."""
        # Try Manim if backend is "auto" or "manim"
        if self.backend in ("auto", "manim"):
            manim = ManimRenderer(self.width, self.height, self.fps)
            if manim._manim_available and self.backend != "moviepy":
                print("  Using Manim renderer")
                return manim.render_scenes(script, audio_segments, subtitles, output_dir)

        # Fall back to MoviePy
        if output_dir is None:
            output_dir = Path(settings.storage_root) / "scenes"
        output_dir.mkdir(parents=True, exist_ok=True)

        audio_map = {}
        if audio_segments:
            for seg in audio_segments:
                audio_map[seg.scene_id] = seg

        videos = []
        for i, scene in enumerate(script.scenes):
            print(f"  Rendering scene {i+1}/{len(script.scenes)}: {scene.title}")
            video_path = output_dir / f"scene_{scene.id}.mp4"

            clip = self._make_scene_clip(scene)
            audio_seg = audio_map.get(scene.id)
            if audio_seg and Path(audio_seg.audio_path).exists():
                from moviepy import AudioFileClip
                audio = AudioFileClip(audio_seg.audio_path)
                clip = clip.with_audio(audio)
                # Use actual audio duration instead of estimated
                clip = clip.with_duration(audio.duration)

            clip.write_videofile(
                str(video_path),
                fps=self.fps,
                codec="libx264",
                audio_codec="aac",
                preset="fast",
                logger=None,
            )

            videos.append(
                SceneVideo(
                    scene_id=scene.id,
                    video_path=str(video_path),
                    duration=audio_seg.duration if audio_seg else scene.estimated_duration,
                    resolution=(self.width, self.height),
                )
            )
        return videos

    def _make_scene_clip(self, scene: ScriptScene) -> VideoClip:
        """Create a VideoClip for a scene."""
        duration = scene.estimated_duration

        # Determine scene type
        types = {ve.element_type for ve in scene.visual_elements}

        if "code" in types:
            return self._make_code_clip(scene, duration)
        elif "formula" in types:
            return self._make_formula_clip(scene, duration)
        else:
            return self._make_text_clip(scene, duration)

    def _make_code_clip(self, scene: ScriptScene, duration: float) -> VideoClip:
        """Create a clip that shows code with animated reveal.

        Real-time frame rendering (no pre-cached frames) to avoid OOM
        on long scenes. Each make_frame call computes one frame on demand.
        """
        code_content = ""
        language = "python"
        highlight_lines: list[int] = []

        for ve in scene.visual_elements:
            if ve.element_type == "code":
                code_content = ve.content
                highlight_lines = ve.highlight_lines
                break

        if not code_content:
            code_content = "# No code content"

        code_lines = code_content.split("\n")
        total_lines = len(code_lines)
        # Calculate how long to show each line (typing effect)
        reveal_time = duration * 0.6  # 60% of duration for typing
        time_per_line = reveal_time / max(total_lines, 1)

        def make_frame(t: float) -> np.ndarray:
            lines_visible = min(int(t / time_per_line) + 1, total_lines) if time_per_line > 0 else total_lines
            highlight_idx = self._get_highlight_line(t, duration, highlight_lines)

            img = self._render_code_frame(
                scene.title,
                code_lines,
                lines_visible,
                highlight_idx,
                language,
            )
            return np.array(img)

        return VideoClip(make_frame, duration=duration)

    def _make_text_clip(self, scene: ScriptScene, duration: float) -> VideoClip:
        """Create a clip that shows text/bullet points with fade-in."""
        text_content = ""
        for ve in scene.visual_elements:
            if ve.element_type == "text":
                text_content = ve.content
                break

        if not text_content:
            text_content = scene.narration

        # Build frames
        fade_duration = 0.5  # seconds

        def make_frame(t: float) -> np.ndarray:
            alpha = min(1.0, t / fade_duration)
            img = self._render_text_frame(scene.title, text_content, alpha, t, duration)
            return np.array(img)

        return VideoClip(make_frame, duration=duration)

    def _make_formula_clip(self, scene: ScriptScene, duration: float) -> VideoClip:
        """Create a clip that shows formula(s) with step-by-step reveal."""
        formulas = []
        for ve in scene.visual_elements:
            if ve.element_type == "formula":
                formulas.append(ve.content)

        text_parts = []
        for ve in scene.visual_elements:
            if ve.element_type == "text":
                text_parts.append(ve.content)

        title = scene.title
        if not text_parts and not formulas:
            text_parts = [scene.narration]

        def make_frame(t: float) -> np.ndarray:
            # Show title first, then text, then formulas
            alpha = min(1.0, t / 0.5)
            img = Image.new("RGB", (self.width, self.height), BG_COLOR)
            draw = ImageDraw.Draw(img)

            font_title = self._get_font(36)
            font_body = self._get_font(24)
            font_formula = self._get_font(32)

            # Title
            y = 50
            draw.text((self.width // 2 - 200, y), title, font=font_title, fill=TEXT_COLOR)
            y += 60

            # Decorative line
            draw.line([(self.width // 2 - 100, y), (self.width // 2 + 100, y)], fill=ACCENT_COLOR, width=2)
            y += 30

            # Text content
            if text_parts and t > 0.5:
                text_alpha = min(1.0, (t - 0.5) / 0.5)
                for tp in text_parts:
                    for line in tp.split("\n"):
                        if line.strip():
                            draw.text((80, y), line.strip(), font=font_body, fill=TEXT_COLOR)
                            y += 35

            # Formulas (appear later)
            if formulas and t > 1.5:
                y += 20
                for formula in formulas:
                    # Render formula as clean text (LaTeX notation)
                    clean = formula.replace("\\", "").replace("{", "").replace("}", "")
                    draw.text((self.width // 2 - 200, y), clean, font=font_formula, fill=ACCENT_COLOR)
                    y += 50

            return np.array(img)

        return VideoClip(make_frame, duration=duration)

    # =============================================================================
    # Frame rendering helpers
    # =============================================================================

    def _render_code_frame(
        self,
        title: str,
        code_lines: list[str],
        lines_visible: int,
        highlight_line_idx: int | None,
        language: str = "python",
    ) -> Any:
        """Render a single frame of a code scene."""
        img = Image.new("RGB", (self.width, self.height), BG_COLOR)
        draw = ImageDraw.Draw(img)

        font_title = self._get_font(32)
        font_code = self._get_font(20, monospace=True)

        # Title bar
        draw.rectangle([(0, 0), (self.width, 60)], fill=(25, 25, 40))
        draw.text((30, 15), f"  {title}", font=font_title, fill=ACCENT_COLOR)

        # Language badge
        lang_text = language.upper()
        bbox = draw.textbbox((0, 0), lang_text, font=font_code)
        w = bbox[2] - bbox[0] + 20
        draw.rectangle([(self.width - w - 30, 18), (self.width - 30, 42)], fill=(40, 40, 60))
        draw.text((self.width - w - 20, 20), lang_text, font=font_code, fill=(180, 180, 200))

        # Code area
        code_top = 70
        line_height = 28

        for i in range(lines_visible):
            if i >= len(code_lines):
                break
            y = code_top + i * line_height
            line = code_lines[i]

            # Line number
            draw.text((20, y), f"{i+1:3d} ", font=font_code, fill=(80, 80, 100))

            # Highlight background
            if i == highlight_line_idx:
                bbox = draw.textbbox((70, y), line, font=font_code)
                x1, y1, x2, y2 = bbox
                draw.rectangle([(10, y1 - 2), (x2 + 20, y2 + 2)], fill=(255, 200, 50, 40))

            # Syntax-colored code
            self._draw_syntax_colored(draw, line, 70, y, font_code)

        return img

    def _render_text_frame(
        self,
        title: str,
        content: str,
        alpha: float,
        t: float,
        duration: float,
    ) -> Any:
        """Render a single frame of a text scene."""
        img = Image.new("RGB", (self.width, self.height), BG_COLOR)
        draw = ImageDraw.Draw(img)

        font_title = self._get_font(40)
        font_body = self._get_font(26)

        # Center title
        title_bbox = draw.textbbox((0, 0), title, font=font_title)
        title_w = title_bbox[2] - title_bbox[0]
        draw.text(((self.width - title_w) // 2, 60), title, font=font_title, fill=ACCENT_COLOR)

        # Decorative line
        draw.line(
            [(self.width // 2 - 120, 110), (self.width // 2 + 120, 110)],
            fill=ACCENT_COLOR,
            width=3,
        )

        # Content lines
        y = 150
        for line in content.split("\n"):
            line = line.strip()
            if not line:
                continue

            # Bullet point detection
            is_bullet = line.startswith("- ") or line.startswith("* ") or re.match(r"^\d+\.\s", line)
            if is_bullet:
                text = re.sub(r"^[-*]|\d+\.\s", "", line).strip()
                draw.text((100, y), f"  {text}", font=font_body, fill=TEXT_COLOR)
                # Bullet dot
                draw.ellipse([(80, y + 5), (92, y + 17)], fill=ACCENT_COLOR)
            else:
                draw.text((80, y), line, font=font_body, fill=TEXT_COLOR)
            y += 40

        # Progress bar at bottom
        progress = min(1.0, t / duration)
        bar_y = self.height - 20
        draw.rectangle([(50, bar_y), (self.width - 50, bar_y + 8)], fill=(40, 40, 60))
        draw.rectangle([(50, bar_y), (50 + int((self.width - 100) * progress), bar_y + 8)], fill=ACCENT_COLOR)

        return img

    def _draw_syntax_colored(self, draw: ImageDraw.ImageDraw, line: str, x: int, y: int, font: Any):
        """Draw a line of code with basic syntax highlighting."""
        # Very basic Python syntax highlighting
        # Keywords
        keywords = {"def", "class", "if", "else", "elif", "for", "while", "return",
                     "import", "from", "as", "try", "except", "finally", "with",
                     "lambda", "yield", "pass", "break", "continue", "and", "or",
                     "not", "in", "is", "True", "False", "None", "self", "print"}

        # Handle comments
        if "#" in line:
            code_part, comment_part = line.split("#", 1)
            self._draw_colored_text(draw, code_part, x, y, font, keywords)
            comment_x = x + draw.textlength(code_part, font=font)
            draw.text((comment_x, y), f" #{comment_part}", font=font, fill=COMMENT_COLOR)
        else:
            self._draw_colored_text(draw, line, x, y, font, keywords)

    def _draw_colored_text(self, draw: ImageDraw.ImageDraw, text: str, x: int, y: int, font: Any, keywords: set):
        """Draw text with basic syntax coloring."""
        # Tokenize simply
        parts = re.split(r'(\s+|[(){}\[\],:=+\-*/<>!&|]+)', text)
        cx = x

        for part in parts:
            if not part:
                continue
            if part in keywords:
                color = KEYWORD_COLOR
            elif part.startswith('"') or part.startswith("'"):
                color = STRING_COLOR
            elif part.isdigit() or (part.replace(".", "").isdigit() and part.count(".") <= 1):
                color = NUMBER_COLOR
            elif part.endswith("("):
                color = FUNC_COLOR
            else:
                color = TEXT_COLOR

            draw.text((cx, y), part, font=font, fill=color)
            cx += draw.textlength(part, font=font)

    def _get_highlight_line(self, t: float, duration: float, highlight_lines: list[int]) -> int | None:
        """Determine which line to highlight at time t."""
        if not highlight_lines:
            return None
        idx = int((t / duration) * len(highlight_lines))
        idx = min(idx, len(highlight_lines) - 1)
        return highlight_lines[idx]

    def _get_font(self, size: int, monospace: bool = False) -> ImageFont.FreeTypeFont:
        """Get a font."""
        # Try common font paths (truetype and opentype)
        font_paths = [
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        ]
        mono_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        ]

        paths = mono_paths if monospace else font_paths
        for p in paths:
            try:
                return ImageFont.truetype(p, size)
            except (OSError, IOError):
                continue

        # Fallback to default
        try:
            return ImageFont.truetype("DejaVuSans.ttf", size)
        except (OSError, IOError):
            return ImageFont.load_default()


# =============================================================================
# Manim Renderer (optional high-quality rendering)
# =============================================================================

import subprocess
import tempfile

from app.utils.manim_builder import ManimSceneBuilder


class ManimRenderer:
    """Render scenes using Manim for high-quality animations.

    Falls back to MoviePy if Manim is not available or rendering fails.
    """

    def __init__(self, width: int = WIDTH, height: int = HEIGHT, fps: int = FPS):
        self.width = width
        self.height = height
        self.fps = fps
        ManimSceneBuilder._resolution = (width, height)
        self._manim_available = self._check_manim()

    @staticmethod
    def _check_manim() -> bool:
        """Check if Manim is installed and working."""
        try:
            result = subprocess.run(
                ["manim", "--version"],
                capture_output=True, text=True, timeout=10,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def render_scenes(
        self,
        script: VideoScript,
        audio_segments: list[AudioSegment] | None = None,
        subtitles: list[SubtitleSegment] | None = None,
        output_dir: Path | None = None,
    ) -> list[SceneVideo]:
        """Render each scene using Manim."""
        if output_dir is None:
            output_dir = Path(settings.storage_root) / "scenes"
        output_dir.mkdir(parents=True, exist_ok=True)

        audio_map = {}
        if audio_segments:
            for seg in audio_segments:
                audio_map[seg.scene_id] = seg

        videos = []
        for i, scene in enumerate(script.scenes):
            print(f"  Rendering scene {i+1}/{len(script.scenes)}: {scene.title} (Manim)")
            video_path = output_dir / f"scene_{scene.id}.mp4"

            try:
                self._render_scene_with_manim(scene, video_path)
            except Exception as e:
                print(f"  Manim failed for scene {scene.id}: {e}, falling back to MoviePy")
                fallback = VideoRenderer(self.width, self.height, self.fps)
                clip = fallback._make_scene_clip(scene)
                audio_seg = audio_map.get(scene.id)
                if audio_seg and Path(audio_seg.audio_path).exists():
                    from moviepy import AudioFileClip
                    audio = AudioFileClip(audio_seg.audio_path)
                    clip = clip.with_audio(audio)
                    clip = clip.with_duration(audio.duration)
                clip.write_videofile(
                    str(video_path),
                    fps=self.fps, codec="libx264", audio_codec="aac",
                    preset="fast", logger=None,
                )

            # Merge audio if available
            audio_seg = audio_map.get(scene.id)
            if audio_seg and Path(audio_seg.audio_path).exists():
                from moviepy import AudioFileClip, VideoFileClip
                video_clip = VideoFileClip(str(video_path))
                audio_clip = AudioFileClip(audio_seg.audio_path)
                video_clip = video_clip.with_audio(audio_clip)
                video_clip = video_clip.with_duration(audio_clip.duration)
                final_path = output_dir / f"scene_{scene.id}_final.mp4"
                video_clip.write_videofile(
                    str(final_path),
                    fps=self.fps, codec="libx264", audio_codec="aac",
                    preset="fast", logger=None,
                )
                video_clip.close()
                audio_clip.close()
                # Replace silent video
                video_path.unlink(missing_ok=True)
                final_path.rename(video_path)
                duration = audio_seg.duration
            else:
                from moviepy import VideoFileClip
                video_clip = VideoFileClip(str(video_path))
                duration = video_clip.duration
                video_clip.close()

            videos.append(
                SceneVideo(
                    scene_id=scene.id,
                    video_path=str(video_path),
                    duration=duration,
                    resolution=(self.width, self.height),
                )
            )
        return videos

    def _render_scene_with_manim(self, scene: ScriptScene, output_path: Path):
        """Render a single scene with Manim via subprocess."""
        class_name, source = ManimSceneBuilder.build_scene(scene)

        with tempfile.NamedTemporaryFile(suffix=".py", delete=False, mode="w") as f:
            f.write(source)
            tmp_py = f.name

        try:
            result = subprocess.run(
                [
                    "manim", "-qm", "--renderer", "cairo",
                    "--media_dir", str(output_path.parent / "manim_media"),
                    tmp_py, class_name,
                ],
                capture_output=True, text=True, timeout=120,
            )
            if result.returncode != 0:
                raise RuntimeError(f"Manim failed: {result.stderr[:500]}")

            # Find the output MP4 (Manim puts it in media_dir/videos/{file}/{quality}/{class}.mp4)
            media_dir = Path(tmp_py).stem
            quality = "720p30"  # -qm = medium quality = 720p30
            output_candidates = list(
                (output_path.parent / "manim_media" / "videos").glob(f"**/{class_name}.mp4")
            )
            if not output_candidates:
                # Try alternate location
                output_candidates = list(
                    Path("/tmp").glob(f"media/videos/**/{class_name}.mp4")
                )
            if not output_candidates:
                raise FileNotFoundError(f"Manim did not produce output video for {class_name}")

            src = output_candidates[0]
            import shutil
            shutil.copy2(str(src), str(output_path))
        finally:
            Path(tmp_py).unlink(missing_ok=True)
