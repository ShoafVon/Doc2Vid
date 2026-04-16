import { Tree } from 'antd';
import { CodeOutlined, FileTextOutlined, FunctionOutlined, PictureOutlined } from '@ant-design/icons';
import type { KnowledgeTree, KnowledgeNode } from '../types';

const typeIcons: Record<string, React.ReactNode> = {
  code: <CodeOutlined />,
  text: <FileTextOutlined />,
  formula: <FunctionOutlined />,
  image: <PictureOutlined />,
};

function treeDataFromKnowledgeTree(tree: KnowledgeTree) {
  function mapNode(node: KnowledgeNode) {
    const icon = typeIcons[node.content_type] || <FileTextOutlined />;
    const title = node.title || `(${node.content_type})`;

    const children: Array<{ key: string; title: React.ReactNode; icon?: React.ReactNode }> = [];

    // Add code blocks as children
    for (const cb of node.code_blocks) {
      const lines = cb.code.split('\n').length;
      children.push({
        key: `code-${cb.line_start}`,
        title: `代码 (${cb.language}, ${lines} 行)`,
        icon: <CodeOutlined />,
      });
    }

    // Add math blocks as children
    for (const mb of node.math_blocks) {
      children.push({
        key: `math-${Math.random()}`,
        title: `公式: ${mb.latex.slice(0, 50)}`,
        icon: <FunctionOutlined />,
      });
    }

    // Add image refs as children
    for (const img of node.images) {
      children.push({
        key: `img-${Math.random()}`,
        title: `图片: ${img.alt_text || img.url || '无标题'}`,
        icon: <PictureOutlined />,
      });
    }

    // Add child nodes recursively
    for (const child of node.children) {
      children.push(mapNode(child));
    }

    return {
      key: node.id,
      title,
      icon,
      children,
    };
  }

  return tree.root_nodes.map(mapNode);
}

export default function KnowledgeTreeViewer({ tree }: { tree: KnowledgeTree }) {
  const data = treeDataFromKnowledgeTree(tree);

  return (
    <div>
      <p style={{ color: '#888', marginBottom: 16 }}>
        共 {tree.root_nodes.length} 个章节，{tree.source_type} 来源
      </p>
      <Tree
        treeData={data}
        defaultExpandAll
        showIcon
        blockNode
      />
    </div>
  );
}
