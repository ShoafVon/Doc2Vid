import { useEffect, useState } from 'react';
import { Button, Space, message, Typography } from 'antd';
import { DownloadOutlined, PlayCircleOutlined } from '@ant-design/icons';
import * as api from '../api/services';

const { Text } = Typography;

interface VideoPlayerProps {
  projectId: string;
}

export default function VideoPlayer({ projectId }: VideoPlayerProps) {
  const [videoUrl, setVideoUrl] = useState<string | null>(null);

  useEffect(() => {
    loadVideo();
  }, [projectId]);

  async function loadVideo() {
    try {
      const rendered = await api.getRenderedVideo(projectId);
      if (rendered) {
        setVideoUrl(`/api/projects/${projectId}/video?t=${Date.now()}`);
      }
    } catch {
      message.info('视频尚未生成完成');
    }
  }

  async function handleDownload() {
    try {
      // Fetch video as blob for download
      const response = await fetch(`/api/projects/${projectId}/video`);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `doc2vid_${projectId}.mp4`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch {
      message.error('下载失败');
    }
  }

  if (!videoUrl) {
    return <Text>视频尚未就绪</Text>;
  }

  return (
    <div style={{ textAlign: 'center' }}>
      <div style={{
        background: '#000',
        borderRadius: 8,
        overflow: 'hidden',
        maxWidth: 800,
        margin: '0 auto 24px',
      }}>
        <video
          src={videoUrl}
          controls
          style={{ width: '100%', maxHeight: 500 }}
          preload="metadata"
        />
      </div>
      <Space>
        <Button type="primary" icon={<PlayCircleOutlined />} onClick={loadVideo}>
          刷新播放
        </Button>
        <Button icon={<DownloadOutlined />} onClick={handleDownload}>
          下载视频
        </Button>
      </Space>
    </div>
  );
}
