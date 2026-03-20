import { useCallback, useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { Card, Button, Modal, Form, Input, Empty, message, Space } from "antd";
import { PlusOutlined, DeleteOutlined, UserOutlined } from "@ant-design/icons";
import { api } from "../api/client";
import type { Character, CharacterCreate } from "../types";
import { mergeCharacter, sortCharacters } from "./characterListState";

export default function CharacterListPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const [characters, setCharacters] = useState<Character[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Character | null>(null);
  const [saving, setSaving] = useState(false);
  const requestIdRef = useRef(0);
  const [form] = Form.useForm();

  const load = useCallback(async () => {
    if (!projectId) return [];
    const requestId = ++requestIdRef.current;
    const data = await api.get<Character[]>(`/projects/${projectId}/characters`);
    const nextCharacters = sortCharacters(data);
    if (requestId === requestIdRef.current) {
      setCharacters(nextCharacters);
    }
    return nextCharacters;
  }, [projectId]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  const handleSave = async (values: CharacterCreate) => {
    if (!projectId || saving) return;
    setSaving(true);
    try {
      if (editing) {
        const updated = await api.put<Character>(
          `/projects/${projectId}/characters/${editing.id}`,
          values
        );
        requestIdRef.current += 1;
        setCharacters((prev) => mergeCharacter(prev, updated));
        message.success("Character updated");
      } else {
        const created = await api.post<Character>(`/projects/${projectId}/characters`, values);
        requestIdRef.current += 1;
        setCharacters((prev) => mergeCharacter(prev, created));
        message.success("Character created");
      }
      setModalOpen(false);
      setEditing(null);
      form.resetFields();
      void load();
    } catch {
      message.error("Operation failed");
    } finally {
      setSaving(false);
    }
  };

  const openEdit = (character: Character) => {
    setEditing(character);
    form.setFieldsValue(character);
    setModalOpen(true);
  };

  const handleDelete = (id: string) => {
    if (!projectId) return;
    Modal.confirm({
      title: "Delete character",
      onOk: async () => {
        await api.delete(`/projects/${projectId}/characters/${id}`);
        await load();
      },
    });
  };

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>Characters</h2>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => {
            setEditing(null);
            form.resetFields();
            setModalOpen(true);
          }}
        >
          Add Character
        </Button>
      </div>

      {characters.length === 0 ? (
        <Empty description="No characters yet" />
      ) : (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))",
            gap: 16,
          }}
        >
          {characters.map((character) => (
            <Card
              key={character.id}
              hoverable
              onClick={() => openEdit(character)}
              actions={[
                <DeleteOutlined
                  key="del"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleDelete(character.id);
                  }}
                />,
              ]}
            >
              <Card.Meta
                avatar={<UserOutlined style={{ fontSize: 24 }} />}
                title={character.name}
                description={
                  <Space direction="vertical" size={0} style={{ width: "100%" }}>
                    {character.description && (
                      <div style={{ fontSize: 13, color: "#666" }}>
                        {character.description.slice(0, 80)}
                        {character.description.length > 80 ? "..." : ""}
                      </div>
                    )}
                    {character.personality && (
                      <div style={{ fontSize: 12, color: "#999" }}>
                        Personality: {character.personality.slice(0, 50)}
                      </div>
                    )}
                  </Space>
                }
              />
            </Card>
          ))}
        </div>
      )}

      <Modal
        title={editing ? "Edit Character" : "New Character"}
        open={modalOpen}
        onCancel={() => {
          if (saving) return;
          setModalOpen(false);
          setEditing(null);
        }}
        onOk={() => form.submit()}
        width={600}
        confirmLoading={saving}
        okButtonProps={{ disabled: saving }}
        cancelButtonProps={{ disabled: saving }}
      >
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item name="name" label="Name" rules={[{ required: true }]}>
            <Input disabled={saving} />
          </Form.Item>
          <Form.Item name="aliases" label="Aliases (JSON array)">
            <Input placeholder='["Alias 1", "Alias 2"]' disabled={saving} />
          </Form.Item>
          <Form.Item name="description" label="Appearance">
            <Input.TextArea rows={2} disabled={saving} />
          </Form.Item>
          <Form.Item name="personality" label="Personality">
            <Input.TextArea rows={2} disabled={saving} />
          </Form.Item>
          <Form.Item name="background" label="Background">
            <Input.TextArea rows={3} disabled={saving} />
          </Form.Item>
          <Form.Item name="relationships" label="Relationships (JSON)">
            <Input.TextArea
              rows={2}
              placeholder='[{"target": "B", "relation": "mentor"}]'
              disabled={saving}
            />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
