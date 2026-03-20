import { Button, Input, Select } from "antd";
import { DeleteOutlined, PlusOutlined } from "@ant-design/icons";
import type { KnowledgeEdge, KnowledgeNode } from "../../api/knowledgeMap";

interface EdgeEditorProps {
  edge: KnowledgeEdge | null;
  nodes: KnowledgeNode[];
  onAdd: (source?: string, target?: string) => void;
  onUpdate: (id: string, patch: Partial<KnowledgeEdge>) => void;
  onDelete: (id: string) => void;
}

const relationOptions = [
  { label: "related_to", value: "related_to" },
  { label: "before", value: "before" },
  { label: "causes", value: "causes" },
  { label: "participates_in", value: "participates_in" },
  { label: "opposes", value: "opposes" },
  { label: "allied_with", value: "allied_with" },
];

export default function EdgeEditor({ edge, nodes, onAdd, onUpdate, onDelete }: EdgeEditorProps) {
  const nodeOptions = nodes.map((node) => ({
    label: `${node.label || "(untitled)"} (${node.type})`,
    value: node.id,
  }));
  return (
    <section className="editor-card">
      <h4>Edge Editor</h4>
      {!edge ? (
        <p className="editor-muted">Select an edge in the graph to edit relationships.</p>
      ) : (
        <div style={{ display: "grid", gap: 8 }}>
          <Select
            placeholder="Source node"
            value={edge.source}
            options={nodeOptions}
            onChange={(value) => onUpdate(edge.id, { source: value })}
          />
          <Select
            placeholder="Target node"
            value={edge.target}
            options={nodeOptions}
            onChange={(value) => onUpdate(edge.id, { target: value })}
          />
          <Select
            value={edge.type}
            options={relationOptions}
            onChange={(value) => onUpdate(edge.id, { type: value })}
          />
          <Input
            placeholder="Edge label"
            value={edge.label ?? ""}
            onChange={(event) => onUpdate(edge.id, { label: event.target.value })}
          />
          <Button danger icon={<DeleteOutlined />} onClick={() => onDelete(edge.id)}>
            Delete Edge
          </Button>
        </div>
      )}
      <div className="editor-actions">
        <Button icon={<PlusOutlined />} onClick={() => onAdd()}>
          Add Relation Edge
        </Button>
      </div>
    </section>
  );
}

