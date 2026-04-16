import { useEffect, useState, useRef } from 'react';
import { useParams } from 'react-router-dom';
import {
  Steps, Button, Upload, message, Typography,
  Spin, Card, Result
} from 'antd';
import { InboxOutlined } from '@ant-design/icons';
import * as api from '../api/services';
import KnowledgeTree from '../components/KnowledgeTree';
import ScriptEditor from '../components/ScriptEditor';
import PipelineProgress from '../components/PipelineProgress';
import VideoPlayer from '../components/VideoPlayer';
import type { KnowledgeTree as KnowledgeTreeType, VideoScript, PipelineStatus } from '../types';

const { Title } = Typography;
const { Dragger } = Upload;

const STEPS = [
  { title: '上传文档', description: '上传 Markdown 文件' },
  { title: '知识树', description: '查看解析结果' },
  { title: '编辑脚本', description: '调整旁白和视觉元素' },
  { title: '生成视频', description: 'AI 渲染视频片段' },
  { title: '预览下载', description: '观看最终视频' },
];

export default function ProjectDetail() {
  const params = useParams<{ id: string }>();
  const projectId = params.id!;
  const [currentStep, setCurrentStep] = useState(0);
  const [tree, setTree] = useState<KnowledgeTreeType | null>(null);
  const [script, setScript] = useState<VideoScript | null>(null);
  const [pipelineStatus, setPipelineStatus] = useState<PipelineStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    loadExistingState();
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [projectId]);

  async function loadExistingState() {
    try {
      const status = await api.getPipelineStatus(projectId);
      setPipelineStatus(status);

      if (status.status === 'completed') {
        setCurrentStep(4);
        return;
      }
      if (status.progress >= 40) {
        setCurrentStep(3);
        return;
      }

      try {
        const treeData = await api.getKnowledgeTree(projectId);
        setTree(treeData);
        setCurrentStep(1);
      } catch { /* ignore */ }

      try {
        const scriptData = await api.getVideoScript(projectId);
        setScript(scriptData);
        setCurrentStep(2);
      } catch { /* ignore */ }

      if (status.status === 'running') {
        setCurrentStep(3);
        startPolling();
      }
    } catch {
      // Fresh project, step 0
    }
  }

  async function handleUpload(file: File) {
    try {
      setLoading(true);
      const result = await api.uploadDocument(projectId, file);
      message.success(`解析完成: ${result.node_count} 个节点`);

      const treeData = await api.getKnowledgeTree(projectId);
      setTree(treeData);
      setCurrentStep(1);
    } catch {
      message.error('上传失败');
    } finally {
      setLoading(false);
    }
    return false;
  }

  async function handleGenerateScript() {
    try {
      setLoading(true);
      message.info('正在生成视频脚本，请稍候...');
      await api.runPipeline(projectId);

      const scriptData = await api.getVideoScript(projectId);
      setScript(scriptData);
      setCurrentStep(2);
      message.success('脚本生成完成');
    } catch {
      message.error('脚本生成失败');
    } finally {
      setLoading(false);
    }
  }

  async function handleSaveScript(updatedScript: VideoScript) {
    try {
      await api.updateVideoScript(projectId, updatedScript);
      setScript(updatedScript);
      message.success('脚本已保存');
    } catch {
      message.error('保存失败');
    }
  }

  async function handleRenderVideo() {
    try {
      setLoading(true);
      setPipelineStatus({
        project_id: projectId,
        current_stage: 'render',
        progress: 0,
        status: 'running',
        error: null,
      });
      setCurrentStep(3);
      startPolling();
      message.info('开始渲染视频...');
    } catch {
      message.error('渲染启动失败');
    } finally {
      setLoading(false);
    }
  }

  function startPolling() {
    if (pollRef.current) clearInterval(pollRef.current);

    pollRef.current = setInterval(async () => {
      try {
        const status = await api.getPipelineStatus(projectId);
        setPipelineStatus(status);

        if (status.status === 'completed') {
          setCurrentStep(4);
          if (pollRef.current) clearInterval(pollRef.current);
          message.success('视频生成完成！');
        } else if (status.status === 'failed') {
          if (pollRef.current) clearInterval(pollRef.current);
          message.error(`渲染失败: ${status.error}`);
        }
      } catch { /* ignore */ }
    }, 2000);
  }

  return (
    <div style={{ maxWidth: 1000, margin: '0 auto', padding: 32 }}>
      <div style={{ display: 'flex', alignItems: 'center', marginBottom: 24 }}>
        <Button onClick={() => window.history.back()} style={{ marginRight: 16 }}>
          返回
        </Button>
        <Title level={3} style={{ margin: 0 }}>项目详情</Title>
      </div>

      <Steps current={currentStep} items={STEPS} style={{ marginBottom: 40 }} />

      {currentStep === 0 && (
        <Dragger
          accept=".md,.pdf,.pptx"
          customRequest={({ file }) => handleUpload(file as File)}
          disabled={loading}
        >
          <p className="ant-upload-drag-icon">
            <InboxOutlined />
          </p>
          <p className="ant-upload-text">点击或拖拽文件到此区域</p>
          <p className="ant-upload-hint">支持 .md / .pdf / .pptx 格式</p>
        </Dragger>
      )}

      {currentStep === 1 && tree && (
        <Card title="知识树预览" extra={
          <Button type="primary" onClick={handleGenerateScript} loading={loading}>
            生成视频脚本
          </Button>
        }>
          <KnowledgeTree tree={tree} />
          <div style={{ marginTop: 24, textAlign: 'center' }}>
            <Button type="primary" size="large" onClick={handleGenerateScript} loading={loading}>
              下一步: 生成脚本
            </Button>
          </div>
        </Card>
      )}

      {currentStep === 2 && script && (
        <ScriptEditor
          script={script}
          onSave={handleSaveScript}
          onNext={handleRenderVideo}
          loading={loading}
        />
      )}

      {currentStep === 3 && (
        <Card title="视频生成中">
          {pipelineStatus && (
            <PipelineProgress
              status={pipelineStatus}
              onRetry={handleRenderVideo}
            />
          )}
        </Card>
      )}

      {currentStep === 4 && (
        <Card title="视频完成">
          <Result
            status="success"
            title="视频渲染完成"
            subTitle="您可以在下方预览或下载最终视频"
          />
          <VideoPlayer projectId={projectId} />
        </Card>
      )}

      <Spin spinning={loading} />
    </div>
  );
}
