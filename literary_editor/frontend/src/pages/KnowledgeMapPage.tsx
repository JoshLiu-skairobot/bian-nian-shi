import { Component, type ReactNode, useEffect } from "react";
import { useParams } from "react-router-dom";
import { Alert, Button, Space, Spin, Tag, Typography, message } from "antd";
import { ReloadOutlined, SaveOutlined } from "@ant-design/icons";
import { useShallow } from "zustand/react/shallow";
import RelationGraph from "../components/knowledge-map/RelationGraph";
import TimelinePanel from "../components/knowledge-map/TimelinePanel";
import NodeEditor from "../components/knowledge-map/NodeEditor";
import EdgeEditor from "../components/knowledge-map/EdgeEditor";
import { useKnowledgeMapStore } from "../stores/knowledgeMapStore";
import "../components/knowledge-map/KnowledgeMap.css";

function useKnowledgeMapPageState() {
  return useKnowledgeMapStore(
    useShallow((state) => ({
      draft: state.draft,
      loading: state.loading,
      saving: state.saving,
      error: state.error,
      selectedNodeId: state.selectedNodeId,
      selectedEdgeId: state.selectedEdgeId,
      selectedTimelineId: state.selectedTimelineId,
      hoveredNodeId: state.hoveredNodeId,
      hoveredTimelineId: state.hoveredTimelineId,
      load: state.load,
      save: state.save,
      resetDraft: state.resetDraft,
      setSelectedNodeId: state.setSelectedNodeId,
      setSelectedEdgeId: state.setSelectedEdgeId,
      setSelectedTimelineId: state.setSelectedTimelineId,
      setHoveredNodeId: state.setHoveredNodeId,
      setHoveredTimelineId: state.setHoveredTimelineId,
      addNode: state.addNode,
      updateNode: state.updateNode,
      removeNode: state.removeNode,
      addEdge: state.addEdge,
      updateEdge: state.updateEdge,
      removeEdge: state.removeEdge,
      addTimelineItem: state.addTimelineItem,
      updateTimelineItem: state.updateTimelineItem,
      removeTimelineItem: state.removeTimelineItem,
    }))
  );
}

class KnowledgeMapErrorBoundary extends Component<
  { children: ReactNode },
  { error: Error | null }
> {
  constructor(props: { children: ReactNode }) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error) {
    console.error("KnowledgeMapPage crashed:", error);
  }

  render() {
    if (this.state.error) {
      return (
        <Alert
          type="error"
          title="Knowledge map render failed"
          description={
            <div>
              <Typography.Paragraph style={{ marginBottom: 8 }}>
                {this.state.error.message}
              </Typography.Paragraph>
              <Typography.Text type="secondary">
                Open the browser console for the full stack trace.
              </Typography.Text>
            </div>
          }
          showIcon
        />
      );
    }
    return this.props.children;
  }
}

function KnowledgeMapPageInner() {
  const { projectId } = useParams<{ projectId: string }>();
  const {
    draft,
    loading,
    saving,
    error,
    selectedNodeId,
    selectedEdgeId,
    selectedTimelineId,
    hoveredNodeId,
    hoveredTimelineId,
    load,
    save,
    resetDraft,
    setSelectedNodeId,
    setSelectedEdgeId,
    setSelectedTimelineId,
    setHoveredNodeId,
    setHoveredTimelineId,
    addNode,
    updateNode,
    removeNode,
    addEdge,
    updateEdge,
    removeEdge,
    addTimelineItem,
    updateTimelineItem,
    removeTimelineItem,
  } = useKnowledgeMapPageState();

  useEffect(() => {
    if (!projectId) {
      return;
    }
    const timer = setTimeout(() => {
      void load(projectId);
    }, 0);
    return () => clearTimeout(timer);
  }, [projectId, load]);

  const selectedNode = draft?.nodes.find((node) => node.id === selectedNodeId) ?? null;
  const selectedEdge = draft?.edges.find((edge) => edge.id === selectedEdgeId) ?? null;

  let activeTimelineNodeId: string | null = null;
  if (draft) {
    const hoveredTimeline = draft.timeline.find((item) => item.id === hoveredTimelineId);
    if (hoveredTimeline?.event_node_id) {
      activeTimelineNodeId = hoveredTimeline.event_node_id;
    } else {
      const selectedTimeline = draft.timeline.find((item) => item.id === selectedTimelineId);
      activeTimelineNodeId = selectedTimeline?.event_node_id ?? null;
    }
  }

  const handleSelectTimeline = (timelineId: string, eventNodeId?: string) => {
    setSelectedTimelineId(timelineId);
    setSelectedEdgeId(null);
    if (eventNodeId) {
      setSelectedNodeId(eventNodeId);
    }
  };

  const handleHoverTimeline = (timelineId: string | null, eventNodeId?: string) => {
    setHoveredTimelineId(timelineId);
    setHoveredNodeId(eventNodeId || null);
  };

  const handleNodeSelect = (nodeId: string) => {
    setSelectedNodeId(nodeId);
    setSelectedEdgeId(null);
    const matchingTimeline = draft?.timeline.find((item) => item.event_node_id === nodeId);
    if (matchingTimeline) {
      setSelectedTimelineId(matchingTimeline.id);
    }
  };

  const handleNodeHover = (nodeId: string | null) => {
    setHoveredNodeId(nodeId);
    if (!nodeId || !draft) {
      setHoveredTimelineId(null);
      return;
    }
    const matchingTimeline = draft.timeline.find((item) => item.event_node_id === nodeId);
    setHoveredTimelineId(matchingTimeline?.id ?? null);
  };

  const handleSave = async () => {
    if (!projectId) {
      return;
    }
    await save(projectId);
    if (!useKnowledgeMapStore.getState().error) {
      message.success("Knowledge map saved");
    }
  };

  if (!projectId) {
    return <Alert type="warning" title="Missing project id in route." />;
  }

  return (
    <div className="knowledge-map-page">
      <header className="knowledge-map-toolbar">
        <div className="knowledge-map-title-wrap">
          <h2 className="knowledge-map-title">Knowledge Map</h2>
          <p className="knowledge-map-subtitle">
            Timeline and relationship graph stay synchronized while you edit.
          </p>
        </div>
        <div className="knowledge-map-actions">
          <Tag color="blue">Project: {projectId}</Tag>
          <Button icon={<ReloadOutlined />} onClick={resetDraft}>
            Reset Draft
          </Button>
          <Button icon={<ReloadOutlined />} onClick={() => void load(projectId)}>
            Reload
          </Button>
          <Button type="primary" icon={<SaveOutlined />} loading={saving} onClick={handleSave}>
            Save Changes
          </Button>
        </div>
      </header>

      {error && <Alert type="error" title={error} />}

      {loading || !draft ? (
        <div style={{ display: "grid", placeItems: "center", flex: 1 }}>
          <Space orientation="vertical" align="center">
            <Spin />
            <span>Loading knowledge map...</span>
          </Space>
        </div>
      ) : (
        <div className="knowledge-map-main">
          <TimelinePanel
            items={draft.timeline}
            selectedTimelineId={selectedTimelineId}
            hoveredTimelineId={hoveredTimelineId}
            activeNodeId={hoveredNodeId || selectedNodeId}
            onSelect={handleSelectTimeline}
            onHover={handleHoverTimeline}
            onAdd={addTimelineItem}
            onDelete={removeTimelineItem}
            onUpdate={updateTimelineItem}
          />

          <section className="knowledge-map-right">
            <div className="graph-panel">
              <header className="graph-panel-header">
                <h3>Relation Graph</h3>
                <Space size={6}>
                  <Tag color="processing">{draft.nodes.length} nodes</Tag>
                  <Tag>{draft.edges.length} edges</Tag>
                </Space>
              </header>
              <div className="graph-wrap">
                <RelationGraph
                  nodes={draft.nodes}
                  edges={draft.edges}
                  selectedNodeId={selectedNodeId}
                  hoveredNodeId={hoveredNodeId}
                  selectedEdgeId={selectedEdgeId}
                  focusNodeId={activeTimelineNodeId}
                  onNodeSelect={handleNodeSelect}
                  onNodeHover={handleNodeHover}
                  onEdgeSelect={(edgeId) => {
                    setSelectedEdgeId(edgeId);
                    setSelectedNodeId(null);
                  }}
                />
              </div>
            </div>

            <div className="editors-wrap">
              <NodeEditor
                node={selectedNode}
                onAdd={addNode}
                onUpdate={updateNode}
                onDelete={removeNode}
              />
              <EdgeEditor
                edge={selectedEdge}
                nodes={draft.nodes}
                onAdd={addEdge}
                onUpdate={updateEdge}
                onDelete={removeEdge}
              />
            </div>
          </section>
        </div>
      )}
    </div>
  );
}

export default function KnowledgeMapPage() {
  return (
    <KnowledgeMapErrorBoundary>
      <KnowledgeMapPageInner />
    </KnowledgeMapErrorBoundary>
  );
}
