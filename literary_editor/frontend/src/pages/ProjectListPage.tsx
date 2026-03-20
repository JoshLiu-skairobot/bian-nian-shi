import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Card, Button, Modal, Form, Input, Space, Empty, message } from "antd";
import { PlusOutlined, DeleteOutlined, BookOutlined } from "@ant-design/icons";
import { projectsApi } from "../api/projects";
import { useProjectStore } from "../stores/projectStore";
import type { Project } from "../types";

export default function ProjectListPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();
  const navigate = useNavigate();
  const setCurrentProject = useProjectStore((s) => s.setCurrentProject);

  const loadProjects = useCallback(async () => {
    setLoading(true);
    try {
      const data = await projectsApi.list();
      setProjects(data);
    } catch {
      message.error("Failed to load projects");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setCurrentProject(null);
      void loadProjects();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadProjects, setCurrentProject]);

  const handleCreate = async (values: { title: string; genre: string; synopsis: string }) => {
    try {
      const p = await projectsApi.create(values);
      setModalOpen(false);
      form.resetFields();
      message.success("Project created");
      navigate(`/projects/${p.id}/chapters`);
    } catch {
      message.error("Failed to create project");
    }
  };

  const handleDelete = (id: string) => {
    Modal.confirm({
      title: "Delete project",
      content: "This action cannot be undone.",
      okText: "Delete",
      okType: "danger",
      onOk: async () => {
        await projectsApi.delete(id);
        message.success("Project deleted");
        await loadProjects();
      },
    });
  };

  const openProject = (project: Project) => {
    setCurrentProject(project);
    navigate(`/projects/${project.id}/chapters`);
  };

  return (
    <div style={{ maxWidth: 1000, margin: "0 auto" }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>Novel Projects</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setModalOpen(true)}>
          New Project
        </Button>
      </div>

      {projects.length === 0 && !loading ? (
        <Empty description="No projects yet. Create one to start writing." />
      ) : (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))",
            gap: 16,
          }}
        >
          {projects.map((project) => (
            <Card
              key={project.id}
              hoverable
              onClick={() => openProject(project)}
              actions={[
                <DeleteOutlined
                  key="delete"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleDelete(project.id);
                  }}
                />,
              ]}
            >
              <Card.Meta
                avatar={<BookOutlined style={{ fontSize: 24 }} />}
                title={project.title}
                description={
                  <Space direction="vertical" size={0}>
                    {project.genre && <span>Genre: {project.genre}</span>}
                    <span>{project.chapter_count} chapters</span>
                    <span style={{ fontSize: 12, color: "#999" }}>
                      {new Date(project.updated_at).toLocaleDateString()}
                    </span>
                  </Space>
                }
              />
            </Card>
          ))}
        </div>
      )}

      <Modal
        title="New Project"
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={() => form.submit()}
      >
        <Form form={form} layout="vertical" onFinish={handleCreate}>
          <Form.Item
            name="title"
            label="Title"
            rules={[{ required: true, message: "Please input a title" }]}
          >
            <Input placeholder="Novel title" />
          </Form.Item>
          <Form.Item name="genre" label="Genre">
            <Input placeholder="Fantasy, Sci-fi, Mystery..." />
          </Form.Item>
          <Form.Item name="synopsis" label="Synopsis">
            <Input.TextArea rows={3} placeholder="Short project summary..." />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}

