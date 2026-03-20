import { Button, Input, Select } from "antd";
import { DeleteOutlined, PlusOutlined } from "@ant-design/icons";
import type { KnowledgeNode, KnowledgeNodeType } from "../../api/knowledgeMap";

interface NodeEditorProps {
  node: KnowledgeNode | null;
  onAdd: (type?: KnowledgeNodeType) => void;
  onUpdate: (id: string, patch: Partial<KnowledgeNode>) => void;
  onDelete: (id: string) => void;
}

const nodeTypeOptions: Array<{ label: string; value: KnowledgeNodeType }> = [
  { label: "Character", value: "character" },
  { label: "Event", value: "event" },
  { label: "World Concept", value: "world_concept" },
  { label: "Chapter Fact", value: "chapter_fact" },
  { label: "Review", value: "review" },
];

export default function NodeEditor({ node, onAdd, onUpdate, onDelete }: NodeEditorProps) {
  return (
    <section className="editor-card">
      <h4>Node Editor</h4>
      {!node ? (
        <p className="editor-muted">Select a node in the graph to edit its content.</p>
      ) : (
        <div style={{ display: "grid", gap: 8 }}>
          <Input
            placeholder="Node label"
            value={node.label}
            onChange={(event) => onUpdate(node.id, { label: event.target.value })}
          />
          <Select
            value={node.type}
            options={nodeTypeOptions}
            onChange={(value) => onUpdate(node.id, { type: value })}
          />
          <Input.TextArea
            rows={3}
            placeholder="Node summary"
            value={node.summary ?? ""}
            onChange={(event) => onUpdate(node.id, { summary: event.target.value })}
          />
          <Button danger icon={<DeleteOutlined />} onClick={() => onDelete(node.id)}>
            Delete Node
          </Button>
        </div>
      )}
      <div className="editor-actions">
        <Button icon={<PlusOutlined />} onClick={() => onAdd("event")}>
          Add Event Node
        </Button>
        <Button icon={<PlusOutlined />} onClick={() => onAdd("character")}>
          Add Character Node
        </Button>
      </div>
    </section>
  );
}

