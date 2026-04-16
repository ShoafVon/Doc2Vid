"""Script generation using LLM API.

Takes a KnowledgeTree and produces a VideoScript with narration
and visual element annotations for each scene.
"""

import json
import uuid

from app.pipeline.types import KnowledgeNode, KnowledgeTree, ScriptScene, VideoScript
from app.utils.llm_client import LLMClient

SYSTEM_PROMPT = """你是一个专业的技术教程视频脚本编写专家。

你的任务是将教程文档转换为视频分镜脚本。每个场景对应 15-60 秒的旁白。

规则：
1. 每个场景覆盖一个连贯的概念点，时长 15-60 秒
2. 旁白用{language}编写，口语化、易懂
3. 视觉元素必须与旁白内容匹配
4. 对于代码场景，指定逐行高亮顺序
5. 对于公式，提供 Manim 可渲染的 LaTeX
6. 代码场景的 content 字段是完整代码块，highlight_lines 指定要高亮的行号（从1开始）
7. 输出必须是有效的 JSON

视觉元素类型 (element_type):
- "code": 代码展示，支持语法高亮和逐行高亮
- "text": 文字/要点展示
- "formula": 数学公式 (LaTeX)
- "image": 图片
- "blank": 空白过渡

动画类型 (animation):
- "fade_in": 淡入
- "type_writer": 打字效果（适合代码逐行出现）
- "slide_in": 滑入
- "zoom": 缩放
"""

USER_PROMPT_TEMPLATE = """请将以下教程内容转换为视频脚本。

教程结构：
{tree_summary}

要求：
- 语言: {language}
- 总场景数: 根据内容复杂度决定，建议 5-20 个场景
- 每个场景时长: 15-60 秒

请输出以下 JSON 格式：
{{
  "scenes": [
    {{
      "id": "scene_001",
      "title": "场景标题",
      "narration": "旁白文本",
      "visual_elements": [
        {{
          "element_type": "code",
          "content": "代码或文字内容",
          "highlight_lines": [1, 2, 3],
          "position": "center",
          "animation": "type_writer",
          "duration_hint": 5.0
        }}
      ],
      "estimated_duration": 30.0,
      "source_node_ids": ["node_id_1"],
      "transition": "fade"
    }}
  ]
}}
"""


class ScriptGenerator:
    def __init__(self, llm_client: LLMClient | None = None, model: str | None = None):
        from app.config import settings
        self.llm = llm_client or LLMClient(model=model or settings.llm_model)

    async def generate(
        self, tree: KnowledgeTree, language: str = "zh"
    ) -> VideoScript:
        tree_summary = self._summarize_tree(tree)
        user_prompt = USER_PROMPT_TEMPLATE.format(
            tree_summary=tree_summary, language=language
        )
        system_prompt = SYSTEM_PROMPT.format(language=language)

        raw = await self.llm.chat(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.3,
            max_tokens=8000,
        )

        # Parse JSON response
        data = json.loads(raw)
        scenes = []
        for s in data.get("scenes", []):
            scene = ScriptScene.model_validate(s)
            scenes.append(scene)

        total_duration = sum(s.estimated_duration for s in scenes)

        return VideoScript(
            id=str(uuid.uuid4())[:8],
            project_id=tree.id,
            title=tree.title,
            scenes=scenes,
            total_estimated_duration=total_duration,
            language=language,
        )

    def _summarize_tree(self, tree: KnowledgeTree) -> str:
        """Create a concise summary of the knowledge tree for the LLM prompt."""
        parts = [f"标题: {tree.title}\n"]
        for node in tree.flatten():
            indent = "  " * self._node_depth(tree, node)
            if node.title:
                parts.append(f"{indent}- [{node.content_type}] {node.title}")
            for cb in node.code_blocks:
                parts.append(
                    f"{indent}  ```{cb.language} ({len(cb.code.splitlines())} 行)```"
                )
            for ms in node.text_segments:
                if ms.text and len(ms.text) > 100:
                    parts.append(f"{indent}  正文: {ms.text[:100]}...")
                elif ms.text:
                    parts.append(f"{indent}  正文: {ms.text}")
            for mb in node.math_blocks:
                parts.append(f"{indent}  公式: {mb.latex[:80]}")
        return "\n".join(parts)

    def _node_depth(
        self, tree: KnowledgeTree, target: KnowledgeNode
    ) -> int:
        """Find the depth of a node in the tree (root=0)."""

        def _walk(nodes: list[KnowledgeNode], depth: int) -> int | None:
            for node in nodes:
                if node.id == target.id:
                    return depth
                child_depth = _walk(node.children, depth + 1)
                if child_depth is not None:
                    return child_depth
            return None

        return _walk(tree.root_nodes, 0) or 0
