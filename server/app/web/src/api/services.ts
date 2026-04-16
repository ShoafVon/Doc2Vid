import { api } from './client';
import type {
  ProjectInfo,
  KnowledgeTree,
  VideoScript,
  PipelineStatus,
  RenderedVideo,
} from '../types';

// Projects
export async function listProjects(): Promise<ProjectInfo[]> {
  const { data } = await api.get<ProjectInfo[]>('/projects/');
  return data;
}

export async function createProject(title: string): Promise<ProjectInfo> {
  const { data } = await api.post<ProjectInfo>('/projects/', { title });
  return data;
}

export async function deleteProject(id: string): Promise<void> {
  await api.delete(`/projects/${id}`);
}

// Pipeline
export async function uploadDocument(
  projectId: string,
  file: File
): Promise<{ tree_id: string; node_count: number }> {
  const formData = new FormData();
  formData.append('file', file);
  const { data } = await api.post(`/pipeline/upload/${projectId}`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

export async function getKnowledgeTree(projectId: string): Promise<KnowledgeTree> {
  const { data } = await api.get(`/pipeline/output/${projectId}/knowledge_tree`);
  return data;
}

export async function getVideoScript(projectId: string): Promise<VideoScript> {
  const { data } = await api.get(`/pipeline/output/${projectId}/video_script`);
  return data;
}

export async function updateVideoScript(
  projectId: string,
  script: VideoScript
): Promise<void> {
  await api.put(`/pipeline/output/${projectId}/video_script`, script);
}

export async function runPipeline(projectId: string): Promise<PipelineStatus> {
  const { data } = await api.post(`/pipeline/run?project_id=${projectId}`, {
    file_path: null,
    stage: 'full',
  });
  return data;
}

export async function getPipelineStatus(projectId: string): Promise<PipelineStatus> {
  const { data } = await api.get(`/pipeline/status/${projectId}`);
  return data;
}

export async function getRenderedVideo(projectId: string): Promise<RenderedVideo | null> {
  try {
    const { data } = await api.get(`/pipeline/output/${projectId}/rendered_video`);
    return data;
  } catch {
    return null;
  }
}

// Video download - returns blob URL
export async function getVideoBlobUrl(projectId: string): Promise<string> {
  return `/api/projects/${projectId}/video`;
}
