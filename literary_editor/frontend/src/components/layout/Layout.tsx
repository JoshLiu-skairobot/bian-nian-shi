import { Outlet, useNavigate, useParams } from "react-router-dom";
import { Layout as AntLayout, Menu } from "antd";
import {
  ApartmentOutlined,
  BookOutlined,
  FieldTimeOutlined,
  GlobalOutlined,
  HomeOutlined,
  TeamOutlined,
} from "@ant-design/icons";
import { useProjectStore } from "../../stores/projectStore";

const { Sider, Content } = AntLayout;

export default function Layout() {
  const navigate = useNavigate();
  const { projectId } = useParams();
  const project = useProjectStore((s) => s.currentProject);

  const menuItems = projectId
    ? [
        { key: "chapters", icon: <BookOutlined />, label: "章节编辑" },
        { key: "characters", icon: <TeamOutlined />, label: "人物设定" },
        { key: "world", icon: <GlobalOutlined />, label: "世界观" },
        { key: "timeline", icon: <FieldTimeOutlined />, label: "时间线" },
        { key: "knowledge-map", icon: <ApartmentOutlined />, label: "知识地图" },
      ]
    : [];

  return (
    <AntLayout style={{ minHeight: "100vh" }}>
      <Sider width={220} theme="light" collapsible>
        <div
          style={{
            padding: "16px",
            textAlign: "center",
            cursor: "pointer",
            fontWeight: "bold",
            fontSize: 16,
          }}
          onClick={() => navigate("/projects")}
        >
          <HomeOutlined /> 文学编辑
        </div>
        {project && (
          <div
            style={{
              padding: "0 16px 8px",
              fontSize: 13,
              color: "#666",
              borderBottom: "1px solid #f0f0f0",
              marginBottom: 8,
            }}
          >
            {project.title}
          </div>
        )}
        <Menu
          mode="inline"
          items={menuItems}
          onClick={({ key }) => navigate(`/projects/${projectId}/${key}`)}
        />
      </Sider>
      <Content style={{ padding: 16, background: "#f5f5f5" }}>
        <Outlet />
      </Content>
    </AntLayout>
  );
}
