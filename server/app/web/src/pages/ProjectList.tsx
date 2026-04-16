import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Button, List, Typography, Modal, message, Empty } from 'antd';
import { PlusOutlined, PlayCircleOutlined, DeleteOutlined } from '@ant-design/icons';
import * as api from '../api/services';
import type { ProjectInfo } from '../types';

const { Title } = Typography;

export default function ProjectList() {
  const [projects, setProjects] = useState<ProjectInfo[]>([]);
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    loadProjects();
  }, []);

  async function loadProjects() {
    try {
      setLoading(true);
      const list = await api.listProjects();
      setProjects(list);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }

  async function handleCreate() {
    try {
      const project = await api.createProject('新教程');
      message.success('项目已创建');
      navigate(`/project/${project.id}`);
    } catch (e) {
      message.error('创建失败');
    }
  }

  async function handleDelete(id: string, title: string) {
    Modal.confirm({
      title: '确认删除',
      content: `确定要删除「${title}」吗？`,
      onOk: async () => {
        try {
          await api.deleteProject(id);
          message.success('已删除');
          loadProjects();
        } catch {
          message.error('删除失败');
        }
      },
    });
  }

  return (
    <div style={{ maxWidth: 900, margin: '0 auto', padding: 40 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 32 }}>
        <Title level={2} style={{ margin: 0 }}>Doc2Vid 教程转视频</Title>
        <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate} size="large">
          新建项目
        </Button>
      </div>

      {projects.length === 0 && !loading ? (
        <Empty description="暂无项目，点击上方按钮创建新项目" />
      ) : (
        <List
          loading={loading}
          grid={{ gutter: 16, xs: 1, sm: 2, md: 3, lg: 3 }}
          dataSource={projects}
          renderItem={(p) => (
            <List.Item>
              <Card
                hoverable
                actions={[
                  <Button
                    type="link"
                    icon={<PlayCircleOutlined />}
                    onClick={() => navigate(`/project/${p.id}`)}
                  >
                    打开
                  </Button>,
                  <Button
                    type="link"
                    danger
                    icon={<DeleteOutlined />}
                    onClick={() => handleDelete(p.id, p.title)}
                  >
                    删除
                  </Button>,
                ]}
              >
                <Card.Meta title={p.title} description={`ID: ${p.id}`} />
              </Card>
            </List.Item>
          )}
        />
      )}
    </div>
  );
}
