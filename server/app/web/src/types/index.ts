// TypeScript types mirroring server pipeline/types.py

export interface ProjectInfo {
  id: string;
  title: string;
}

export interface KnowledgeTree {
  id: string;
  title: string;
  source_type: string;
  root_nodes: KnowledgeNode[];
  metadata: Record<string, unknown>;
}

export interface KnowledgeNode {
  id: string;
  title: string;
  content_type: string;
  text_segments: TextSegment[];
  code_blocks: CodeBlock[];
  images: ImageRef[];
  math_blocks: MathBlock[];
  children: KnowledgeNode[];
  metadata: Record<string, unknown>;
}

export interface TextSegment {
  text: string;
  heading_level: number;
}

export interface CodeBlock {
  language: string;
  code: string;
  line_start: number;
  line_end: number;
  file_path: string | null;
}

export interface ImageRef {
  url: string | null;
  alt_text: string;
  base64: string | null;
}

export interface MathBlock {
  latex: string;
  inline: boolean;
}

export interface VideoScript {
  id: string;
  project_id: string;
  title: string;
  scenes: ScriptScene[];
  total_estimated_duration: number;
  language: string;
  metadata: Record<string, unknown>;
}

export interface ScriptScene {
  id: string;
  title: string;
  narration: string;
  visual_elements: VisualElement[];
  estimated_duration: number;
  source_node_ids: string[];
  transition: string;
}

export interface VisualElement {
  element_type: string;
  content: string;
  highlight_lines: number[];
  position: string;
  animation: string;
  duration_hint: number;
}

export interface AudioSegment {
  scene_id: string;
  audio_path: string;
  duration: number;
  sample_rate: number;
  voice_id: string;
}

export interface SceneVideo {
  scene_id: string;
  video_path: string;
  duration: number;
  resolution: [number, number];
}

export interface PipelineStatus {
  project_id: string;
  current_stage: string | null;
  progress: number;
  status: 'pending' | 'running' | 'completed' | 'failed';
  error: string | null;
}

export interface RenderedVideo {
  project_id: string;
  video_path: string;
  duration: number;
  resolution: [number, number];
  file_size: number;
  subtitle_file: string | null;
  created_at: string;
}
