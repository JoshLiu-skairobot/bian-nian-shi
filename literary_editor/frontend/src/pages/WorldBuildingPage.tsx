import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Card, Input, Button, message, Spin } from "antd";
import { SaveOutlined } from "@ant-design/icons";
import { api } from "../api/client";
import type { WorldData } from "../types";

const sections: { key: keyof WorldData; label: string; placeholder: string }[] = [
  { key: "geography", label: "地理环境", placeholder: "描述世界的地理环境、大陆、国家..." },
  { key: "magic_system", label: "力量体系", placeholder: "魔法/修仙/科技体系的规则和层级..." },
  { key: "politics", label: "政治格局", placeholder: "国家、势力、组织的关系..." },
  { key: "technology", label: "科技水平", placeholder: "世界的科技/文明发展水平..." },
  { key: "customs", label: "风俗文化", placeholder: "种族、宗教、节日、习俗..." },
  { key: "history", label: "历史大事", placeholder: "世界历史中的重大事件..." },
  { key: "other", label: "其他设定", placeholder: "其他世界观相关设定..." },
];

export default function WorldBuildingPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const [data, setData] = useState<WorldData>({
    geography: "", magic_system: "", politics: "",
    technology: "", customs: "", history: "", other: "",
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!projectId) return;
    api.get<WorldData>(`/projects/${projectId}/world`).then((d) => {
      setData(d);
      setLoading(false);
    });
  }, [projectId]);

  const handleSave = async () => {
    if (!projectId) return;
    setSaving(true);
    try {
      await api.put(`/projects/${projectId}/world`, data);
      message.success("世界观设定已保存");
    } catch {
      message.error("保存失败");
    }
    setSaving(false);
  };

  if (loading) return <Spin />;

  return (
    <div style={{ maxWidth: 800, margin: "0 auto" }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>世界观设定</h2>
        <Button type="primary" icon={<SaveOutlined />} onClick={handleSave} loading={saving}>
          保存
        </Button>
      </div>

      {sections.map((s) => (
        <Card key={s.key} title={s.label} size="small" style={{ marginBottom: 12 }}>
          <Input.TextArea
            rows={4}
            placeholder={s.placeholder}
            value={data[s.key]}
            onChange={(e) => setData({ ...data, [s.key]: e.target.value })}
          />
        </Card>
      ))}
    </div>
  );
}
