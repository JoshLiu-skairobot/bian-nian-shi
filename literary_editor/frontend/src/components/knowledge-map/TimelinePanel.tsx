import { Button, Input, InputNumber } from "antd";
import { DeleteOutlined, PlusOutlined } from "@ant-design/icons";
import type { KnowledgeTimelineItem } from "../../api/knowledgeMap";

interface TimelinePanelProps {
  items: KnowledgeTimelineItem[];
  selectedTimelineId: string | null;
  hoveredTimelineId: string | null;
  activeNodeId: string | null;
  onSelect: (id: string, eventNodeId?: string) => void;
  onHover: (id: string | null, eventNodeId?: string) => void;
  onAdd: () => void;
  onDelete: (id: string) => void;
  onUpdate: (id: string, patch: Partial<KnowledgeTimelineItem>) => void;
}

export default function TimelinePanel({
  items,
  selectedTimelineId,
  hoveredTimelineId,
  activeNodeId,
  onSelect,
  onHover,
  onAdd,
  onDelete,
  onUpdate,
}: TimelinePanelProps) {
  const selected = items.find((item) => item.id === selectedTimelineId) ?? null;

  return (
    <section className="timeline-panel">
      <header className="timeline-panel-header">
        <h3>Event Timeline</h3>
        <Button type="primary" size="small" icon={<PlusOutlined />} onClick={onAdd}>
          Add
        </Button>
      </header>

      <div className="timeline-list">
        {items.map((item) => {
          const isActive =
            item.id === selectedTimelineId ||
            item.id === hoveredTimelineId ||
            (!!activeNodeId && item.event_node_id === activeNodeId);
          const isDimmed = !!activeNodeId && item.event_node_id !== activeNodeId;
          return (
            <article
              key={item.id}
              className={`timeline-item${isActive ? " is-active" : ""}${isDimmed ? " is-dimmed" : ""}`}
              onMouseEnter={() => onHover(item.id, item.event_node_id)}
              onMouseLeave={() => onHover(null)}
              onClick={() => onSelect(item.id, item.event_node_id)}
            >
              <div className="timeline-item-label">{item.label || "Untitled Event"}</div>
              <div className="timeline-item-desc">{item.description || "No description yet."}</div>
              <div className="timeline-item-meta">
                Step {item.order_index} {item.time_label ? `| ${item.time_label}` : ""}
              </div>
            </article>
          );
        })}
      </div>

      <div style={{ borderTop: "1px solid #f0f0f4", padding: 10 }}>
        <h4 style={{ margin: "0 0 8px", fontSize: 13 }}>Timeline Event Editor</h4>
        {!selected ? (
          <p className="editor-muted">Select an event from the timeline to edit it.</p>
        ) : (
          <div style={{ display: "grid", gap: 8 }}>
            <Input
              placeholder="Event label"
              value={selected.label}
              onChange={(event) =>
                onUpdate(selected.id, {
                  label: event.target.value,
                })
              }
            />
            <Input.TextArea
              rows={2}
              placeholder="Description"
              value={selected.description ?? ""}
              onChange={(event) =>
                onUpdate(selected.id, {
                  description: event.target.value,
                })
              }
            />
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
              <InputNumber
                style={{ width: "100%" }}
                min={0}
                value={selected.order_index}
                onChange={(value) =>
                  onUpdate(selected.id, {
                    order_index: Number(value ?? 0),
                  })
                }
              />
              <Input
                placeholder="Time label"
                value={selected.time_label ?? ""}
                onChange={(event) =>
                  onUpdate(selected.id, {
                    time_label: event.target.value,
                  })
                }
              />
            </div>
            <Input
              placeholder="Linked event node id"
              value={selected.event_node_id ?? ""}
              onChange={(event) =>
                onUpdate(selected.id, {
                  event_node_id: event.target.value,
                })
              }
            />
            <Button
              danger
              icon={<DeleteOutlined />}
              onClick={() => onDelete(selected.id)}
            >
              Delete Event
            </Button>
          </div>
        )}
      </div>
    </section>
  );
}

