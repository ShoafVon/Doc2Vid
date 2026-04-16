import { useState } from 'react';
import { Table, Button, Space, Input, InputNumber, Select, message, Card } from 'antd';
import { SaveOutlined, ArrowRightOutlined, CodeOutlined } from '@ant-design/icons';
import type { VideoScript, ScriptScene } from '../types';

const { TextArea } = Input;

interface ScriptEditorProps {
  script: VideoScript;
  onSave: (script: VideoScript) => void;
  onNext: () => void;
  loading: boolean;
}

export default function ScriptEditor({ script, onSave, onNext, loading }: ScriptEditorProps) {
  const [scenes, setScenes] = useState<ScriptScene[]>(script.scenes);
  const [viewMode, setViewMode] = useState<'table' | 'json'>('table');
  const [jsonText, setJsonText] = useState('');

  function updateScene(index: number, field: keyof ScriptScene, value: unknown) {
    setScenes(prev => prev.map((s, i) =>
      i === index ? { ...s, [field]: value } : s
    ));
  }

  function handleSave() {
    const updated = { ...script, scenes, total_estimated_duration: scenes.reduce((a, s) => a + s.estimated_duration, 0) };
    onSave(updated);
  }

  function handleJsonView() {
    const updated = { ...script, scenes, total_estimated_duration: scenes.reduce((a, s) => a + s.estimated_duration, 0) };
    setJsonText(JSON.stringify(updated, null, 2));
    setViewMode('json');
  }

  function handleJsonSave() {
    try {
      const parsed = JSON.parse(jsonText);
      setScenes(parsed.scenes);
      setViewMode('table');
      message.success('JSON 已更新');
    } catch {
      message.error('JSON 格式错误');
    }
  }

  const columns = [
    {
      title: '#',
      width: 50,
      render: (_v: unknown, _r: ScriptScene, idx: number) => idx + 1,
    },
    {
      title: '场景标题',
      width: 150,
      render: (val: string, _r: ScriptScene, idx: number) => (
        <Input value={val} onChange={e => updateScene(idx, 'title', e.target.value)} size="small" />
      ),
    },
    {
      title: '旁白文本',
      width: 350,
      render: (val: string, _r: ScriptScene, idx: number) => (
        <TextArea
          value={val}
          onChange={e => updateScene(idx, 'narration', e.target.value)}
          autoSize={{ minRows: 2, maxRows: 4 }}
          size="small"
        />
      ),
    },
    {
      title: '视觉元素',
      width: 150,
      render: (_v: unknown, record: ScriptScene) => {
        const types = record.visual_elements.map(e => e.element_type).join(', ');
        return <code style={{ fontSize: 12 }}>{types || '无'}</code>;
      },
    },
    {
      title: '时长(s)',
      width: 80,
      render: (val: number, _r: ScriptScene, idx: number) => (
        <InputNumber
          value={val}
          onChange={v => updateScene(idx, 'estimated_duration', v ?? 0)}
          size="small"
          min={1}
          max={300}
          style={{ width: 80 }}
        />
      ),
    },
    {
      title: '转场',
      width: 100,
      render: (val: string, _r: ScriptScene, idx: number) => (
        <Select
          value={val}
          onChange={v => updateScene(idx, 'transition', v)}
          size="small"
          style={{ width: 90 }}
          options={[
            { value: 'fade', label: '淡入' },
            { value: 'cut', label: '切镜' },
            { value: 'wipe', label: '擦拭' },
            { value: 'slide', label: '滑动' },
            { value: 'dissolve', label: '溶解' },
          ]}
        />
      ),
    },
  ];

  const totalDuration = scenes.reduce((a, s) => a + s.estimated_duration, 0);

  return (
    <Card
      title={`视频脚本编辑 (${scenes.length} 个场景, 总时长 ${totalDuration.toFixed(0)}s)`}
      extra={
        <Space>
          <Button icon={<CodeOutlined />} onClick={handleJsonView}>
            JSON 视图
          </Button>
          <Button type="primary" icon={<SaveOutlined />} onClick={handleSave}>
            保存
          </Button>
          <Button type="primary" icon={<ArrowRightOutlined />} onClick={onNext} loading={loading}>
            开始渲染
          </Button>
        </Space>
      }
    >
      {viewMode === 'table' ? (
        <Table
          columns={columns}
          dataSource={scenes}
          rowKey="id"
          size="small"
          pagination={false}
          scroll={{ y: 500 }}
        />
      ) : (
        <div>
          <TextArea
            value={jsonText}
            onChange={e => setJsonText(e.target.value)}
            autoSize={{ minRows: 20, maxRows: 40 }}
            style={{ fontFamily: 'monospace', fontSize: 12 }}
          />
          <Button type="primary" onClick={handleJsonSave} style={{ marginTop: 8 }}>
            应用 JSON 修改
          </Button>
        </div>
      )}
    </Card>
  );
}
