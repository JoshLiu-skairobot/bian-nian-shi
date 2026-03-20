import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ConfigProvider } from "antd";
import zhCN from "antd/locale/zh_CN";
import Layout from "./components/layout/Layout";
import ProjectListPage from "./pages/ProjectListPage";
import ChapterEditorPage from "./pages/ChapterEditorPage";
import CharacterListPage from "./pages/CharacterListPage";
import WorldBuildingPage from "./pages/WorldBuildingPage";
import TimelinePage from "./pages/TimelinePage";
import KnowledgeMapPage from "./pages/KnowledgeMapPage";

const queryClient = new QueryClient();

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ConfigProvider locale={zhCN}>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<Navigate to="/projects" replace />} />
            <Route element={<Layout />}>
              <Route path="/projects" element={<ProjectListPage />} />
              <Route path="/projects/:projectId" element={<Navigate to="chapters" replace />} />
              <Route path="/projects/:projectId/chapters" element={<ChapterEditorPage />} />
              <Route path="/projects/:projectId/characters" element={<CharacterListPage />} />
              <Route path="/projects/:projectId/world" element={<WorldBuildingPage />} />
              <Route path="/projects/:projectId/timeline" element={<TimelinePage />} />
              <Route path="/projects/:projectId/knowledge-map" element={<KnowledgeMapPage />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </ConfigProvider>
    </QueryClientProvider>
  );
}
