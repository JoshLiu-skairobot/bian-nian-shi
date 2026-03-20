import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Button, Card, Empty, Form, Input, Modal, Timeline, message } from "antd";
import { PlusOutlined, DeleteOutlined } from "@ant-design/icons";
import { api } from "../api/client";
import type { TimelineEvent, TimelineEventCreate } from "../types";

export default function TimelinePage() {
  const { projectId } = useParams<{ projectId: string }>();
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();

  const load = useCallback(async () => {
    if (!projectId) return;
    const data = await api.get<TimelineEvent[]>(`/projects/${projectId}/timeline`);
    setEvents(data);
  }, [projectId]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  const handleCreate = async (values: TimelineEventCreate) => {
    if (!projectId) return;
    await api.post(`/projects/${projectId}/timeline`, values);
    setModalOpen(false);
    form.resetFields();
    message.success("Event added");
    await load();
  };

  const handleDelete = async (id: string) => {
    if (!projectId) return;
    await api.delete(`/projects/${projectId}/timeline/${id}`);
    await load();
  };

  return (
    <div style={{ maxWidth: 700, margin: "0 auto" }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>Timeline</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setModalOpen(true)}>
          Add Event
        </Button>
      </div>

      {events.length === 0 ? (
        <Empty description="No timeline events yet" />
      ) : (
        <Timeline
          items={events.map((event) => ({
            children: (
              <Card size="small" style={{ marginBottom: 8 }}>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <div>
                    <strong>{event.label}</strong>
                    <div style={{ color: "#666", fontSize: 13 }}>{event.description}</div>
                  </div>
                  <DeleteOutlined
                    style={{ color: "#ff4d4f", cursor: "pointer" }}
                    onClick={() => {
                      void handleDelete(event.id);
                    }}
                  />
                </div>
              </Card>
            ),
          }))}
        />
      )}

      <Modal
        title="Add Timeline Event"
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={() => form.submit()}
      >
        <Form form={form} layout="vertical" onFinish={handleCreate}>
          <Form.Item name="label" label="Time Label" rules={[{ required: true }]}>
            <Input placeholder="Year 1 - Spring" />
          </Form.Item>
          <Form.Item name="description" label="Description">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item name="character_ids" label="Related Characters (JSON array)">
            <Input placeholder='["char-id-1", "char-id-2"]' />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}

