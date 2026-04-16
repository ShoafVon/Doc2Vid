import { Progress, Space, Tag, Button, Typography } from 'antd';
import { ReloadOutlined, CheckCircleOutlined, CloseCircleOutlined } from '@ant-design/icons';
import type { PipelineStatus } from '../types';

const { Text } = Typography;

const stageLabels: Record<string, string> = {
  parse: '解析文档',
  generate_script: '生成脚本',
  synthesize: '语音合成',
  align: '字幕对齐',
  render: '视频渲染',
  compose: '视频合成',
};

const statusColors: Record<string, string> = {
  pending: 'default',
  running: 'processing',
  completed: 'success',
  failed: 'error',
};

interface PipelineProgressProps {
  status: PipelineStatus;
  onRetry?: () => void;
}

export default function PipelineProgress({ status, onRetry }: PipelineProgressProps) {
  const stageLabel = status.current_stage ? stageLabels[status.current_stage] : '';

  return (
    <div style={{ textAlign: 'center', padding: 24 }}>
      <Space direction="vertical" size="large" style={{ width: '100%' }}>
        <div>
          <Tag color={statusColors[status.status]} style={{ fontSize: 14, padding: '4px 12px' }}>
            {status.status === 'running' && '运行中'}
            {status.status === 'completed' && '已完成'}
            {status.status === 'failed' && '失败'}
            {status.status === 'pending' && '等待中'}
          </Tag>
        </div>

        <Progress
          percent={Math.round(status.progress)}
          status={
            status.status === 'completed' ? 'success' :
            status.status === 'failed' ? 'exception' :
            'active'
          }
          strokeColor={{
            '0%': '#108ee9',
            '100%': '#87d068',
          }}
        />

        <div>
          <Text strong>当前阶段: </Text>
          <Text>{stageLabel || '无'}</Text>
        </div>

        {status.error && (
          <div style={{ color: 'red' }}>
            <CloseCircleOutlined /> {status.error}
          </div>
        )}

        {status.status === 'completed' && (
          <div style={{ color: '#52c41a' }}>
            <CheckCircleOutlined /> 全部完成！
          </div>
        )}

        {status.status === 'failed' && onRetry && (
          <Button icon={<ReloadOutlined />} onClick={onRetry}>
            重试
          </Button>
        )}
      </Space>
    </div>
  );
}
