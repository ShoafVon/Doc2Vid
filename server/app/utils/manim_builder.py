"""Manim scene builder - generates Manim Python code dynamically.

Generates Manim scene code from VideoScript scenes. Compatible with Manim 0.20+.

Scene types:
1. CodeScene: code with syntax highlighting, line-by-line animation
2. TextScene: bullet points, explanations with fade-in
3. FormulaScene: formulas rendered as styled Text (MathTex requires LaTeX)
4. MixedScene: combination of above
"""

import textwrap
from app.pipeline.types import ScriptScene

CJK_FONT = "Noto Sans CJK SC"
CODE_FONT = "DejaVu Sans Mono"


def _build_scene_class(class_name: str, body_lines: list[str], imports: list[str] | None = None, resolution: tuple[int, int] | None = None) -> str:
    """Build a complete Manim scene Python file.

    Args:
        class_name: The scene class name
        body_lines: List of lines for the method body (NOT indented)
        imports: Import lines
        resolution: (width, height) in pixels, e.g. (1280, 720)
    """
    import_lines = imports or ["from manim import *"]
    # Inject resolution config if specified
    if resolution:
        import_lines.append(f"config.pixel_width = {resolution[0]}")
        import_lines.append(f"config.pixel_height = {resolution[1]}")
    # 8 spaces = 4 for class + 4 for method body
    body = textwrap.indent("\n".join(body_lines) + "\n", "        ")
    return "\n".join(import_lines) + f"\n\nclass {class_name}(Scene):\n    def construct(self):\n{body}"


class ManimSceneBuilder:
    """Generate Manim Python code for each scene type."""

    _resolution: tuple[int, int] = (1280, 720)

    @staticmethod
    def build_code_scene(scene: ScriptScene) -> str:
        """Generate Manim code for a code-focused scene."""
        code_content = ""
        language = "python"
        highlight_lines = []

        for ve in scene.visual_elements:
            if ve.element_type == "code":
                code_content = ve.content
                language = ve.content.split("\n")[0] if "\n" not in ve.content else "python"
                highlight_lines = ve.highlight_lines
                break

        if not code_content:
            code_content = "# No code content"

        code_lines = code_content.strip().split("\n")
        duration = max(scene.estimated_duration, 3.0)
        reveal_time = duration * 0.6
        wait_time = duration * 0.4

        class_name = f"Scene_{scene.id.replace('-', '_')}"

        body = [
            'self.camera.background_color = "#0f0f19"',
            "",
            "# Title",
            f'title = Text("{scene.title}", font="{CJK_FONT}", font_size=32, color="#64b4ff")',
            "title.to_edge(UP, buff=0.3)",
            "self.play(Write(title), run_time=0.8)",
            "self.wait(0.3)",
            "",
            "# Code lines",
            "code_group = VGroup()",
        ]

        for i, line in enumerate(code_lines):
            escaped = line.replace('"', '\\"')
            line_num = i + 1
            body.append(f'ln = Text("{line_num:3d}  {escaped}", font="{CODE_FONT}", font_size=14, color="#f0f0f0")')
            body.append("code_group.add(ln)")

        body.append("")
        body.append("# Reveal lines one by one")
        body.append(f"reveal_time = {reveal_time}")
        body.append(f"total_lines = {len(code_lines)}")
        body.append("time_per_line = reveal_time / max(total_lines, 1)")
        body.append("for i, line_mobj in enumerate(code_group):")
        body.append("    self.play(FadeIn(line_mobj, shift=RIGHT * 0.3), run_time=time_per_line / max(total_lines, 1) * 3)")

        if highlight_lines:
            body.append("")
            body.append("# Highlight key lines")
            for hl in highlight_lines:
                if hl <= len(code_lines):
                    body.append(f"self.play(code_group[{hl-1}].animate.set_color('#ffc832'), run_time=0.3)")
                    body.append("self.wait(0.5)")
                    body.append(f"self.play(code_group[{hl-1}].animate.set_color('#f0f0f0'), run_time=0.2)")

        body.append(f"self.wait({wait_time:.1f})")
        body.append("self.play(FadeOut(title), FadeOut(code_group))")

        imports = ["from manim import *"]
        return _build_scene_class(class_name, body, imports, ManimSceneBuilder._resolution)

    @staticmethod
    def build_text_scene(scene: ScriptScene) -> str:
        """Generate Manim code for a text-focused scene."""
        class_name = f"Scene_{scene.id.replace('-', '_')}"
        duration = max(scene.estimated_duration, 3.0)
        fade_time = min(0.8, duration * 0.15)

        bullets = []
        for ve in scene.visual_elements:
            if ve.element_type == "text":
                for line in ve.content.split("\n"):
                    line = line.strip()
                    if line:
                        bullets.append(line)

        body = [
            'self.camera.background_color = "#0f0f19"',
            "",
            "# Title",
            f'title = Text("{scene.title}", font="{CJK_FONT}", font_size=36, color="#64b4ff")',
            "title.to_edge(UP, buff=0.5)",
            "self.play(Write(title), run_time=0.8)",
            "self.wait(0.3)",
            "",
            "# Decorative line",
            'line = Line(LEFT * 3, RIGHT * 3, color="#64b4ff")',
            "line.next_to(title, DOWN, buff=0.3)",
            "self.play(Create(line), run_time=0.5)",
            "",
            "# Content bullets",
            "content_group = VGroup()",
        ]

        for i, bullet in enumerate(bullets):
            escaped = bullet.replace('"', '\\"')
            is_bullet_marker = escaped.startswith("- ") or escaped.startswith("* ")
            if is_bullet_marker:
                escaped = escaped[2:]
            body.append(f'item = Text("{escaped}", font="{CJK_FONT}", font_size=24, color="#f0f0f0")')
            body.append("content_group.add(item)")

        body.append("")
        body.append("content_group.arrange(DOWN, aligned_edge=LEFT, buff=0.35)")
        body.append("content_group.next_to(line, DOWN, buff=0.5)")
        body.append("")
        body.append("# Fade in each bullet")
        for i in range(len(bullets)):
            body.append(f"self.play(FadeIn(content_group[{i}], shift=UP * 0.3), run_time={fade_time})")
            body.append(f"self.wait(0.3)")

        body.append(f"self.wait({duration * 0.3:.1f})")
        body.append("self.play(FadeOut(title), FadeOut(line), FadeOut(content_group))")

        imports = ["from manim import *"]
        return _build_scene_class(class_name, body, imports, ManimSceneBuilder._resolution)

    @staticmethod
    def build_formula_scene(scene: ScriptScene) -> str:
        """Generate Manim code for a math/formula scene (using Text, no LaTeX)."""
        class_name = f"Scene_{scene.id.replace('-', '_')}"
        duration = max(scene.estimated_duration, 3.0)

        formulas = []
        text_parts = []
        for ve in scene.visual_elements:
            if ve.element_type == "formula":
                formulas.append(ve.content)
            elif ve.element_type == "text":
                text_parts.extend(ve.content.split("\n"))

        body = [
            'self.camera.background_color = "#0f0f19"',
            "",
            "# Title",
            f'title = Text("{scene.title}", font="{CJK_FONT}", font_size=36, color="#64b4ff")',
            "title.to_edge(UP, buff=0.5)",
            "self.play(Write(title), run_time=0.8)",
            "self.wait(0.3)",
            "",
            "# Decorative line",
            'line = Line(LEFT * 3, RIGHT * 3, color="#64b4ff")',
            "line.next_to(title, DOWN, buff=0.3)",
            "self.play(Create(line), run_time=0.5)",
        ]

        y_offset = 0
        if text_parts:
            body.append("")
            body.append("# Text content")
            for tp in text_parts:
                escaped = tp.strip().replace('"', '\\"')
                if escaped:
                    body.append(f'text = Text("{escaped}", font="{CJK_FONT}", font_size=24, color="#f0f0f0")')
                    body.append(f"text.next_to(line, DOWN, buff=0.5)")
                    body.append("self.play(FadeIn(text, shift=UP * 0.2), run_time=0.5)")
                    y_offset = 0.5

        if formulas:
            body.append("")
            body.append("# Formula (styled as large colored text since LaTeX is not available)")
            for formula in formulas:
                clean = formula.replace("\\", "").replace("{", "").replace("}", "")
                escaped = clean.replace('"', '\\"')
                body.append(
                    f'formula = Text("{escaped}", font="{CJK_FONT}", font_size=32, color="#ffc832")'
                )
                body.append(f"formula.next_to(line, DOWN, buff={y_offset + 0.5})")
                body.append("self.play(Write(formula), run_time=1.0)")
                body.append("self.wait(1.0)")

        body.append(f"self.wait({duration * 0.3:.1f})")
        body.append("self.play(FadeOut(title), FadeOut(line))")
        # Fade out all mobjects except camera
        body.append("for m in self.mobjects:")
        body.append("    self.play(FadeOut(m), run_time=0.3)")

        imports = ["from manim import *"]
        return _build_scene_class(class_name, body, imports, ManimSceneBuilder._resolution)

    @staticmethod
    def build_scene(scene: ScriptScene) -> tuple[str, str]:
        """Auto-detect scene type and build appropriate Manim code.

        Returns: (class_name, python_source_code)
        """
        types = {ve.element_type for ve in scene.visual_elements}

        class_name = f"Scene_{scene.id.replace('-', '_')}"

        if "code" in types:
            return class_name, ManimSceneBuilder.build_code_scene(scene)
        elif "formula" in types:
            return class_name, ManimSceneBuilder.build_formula_scene(scene)
        else:
            return class_name, ManimSceneBuilder.build_text_scene(scene)
