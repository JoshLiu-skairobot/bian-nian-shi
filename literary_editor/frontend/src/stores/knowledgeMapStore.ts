import { create } from "zustand";
import {
  knowledgeMapApi,
  type KnowledgeEdge,
  type KnowledgeMapChangeSet,
  type KnowledgeMapResponse,
  type KnowledgeNode,
  type KnowledgeNodeType,
  type KnowledgeTimelineItem,
} from "../api/knowledgeMap";

const CLIENT_PREFIX = "client";

function createId(kind: string): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `${CLIENT_PREFIX}-${kind}-${crypto.randomUUID()}`;
  }
  return `${CLIENT_PREFIX}-${kind}-${Date.now()}-${Math.floor(Math.random() * 1_000_000)}`;
}

function cloneSnapshot(snapshot: KnowledgeMapResponse): KnowledgeMapResponse {
  return {
    nodes: snapshot.nodes.map((node) => ({ ...node, metadata: node.metadata ?? {} })),
    edges: snapshot.edges.map((edge) => ({ ...edge, metadata: edge.metadata ?? {} })),
    timeline: snapshot.timeline.map((item) => ({
      ...item,
      metadata: item.metadata ?? {},
    })),
    stats: snapshot.stats ? { ...snapshot.stats } : undefined,
  };
}

function buildChangeSet(
  snapshot: KnowledgeMapResponse,
  draft: KnowledgeMapResponse
): KnowledgeMapChangeSet {
  const snapshotNodeIds = new Set(snapshot.nodes.map((n) => n.id));
  const draftNodeIds = new Set(draft.nodes.map((n) => n.id));
  const snapshotEdgeIds = new Set(snapshot.edges.map((e) => e.id));
  const draftEdgeIds = new Set(draft.edges.map((e) => e.id));

  const deleteNodeIds = [...snapshotNodeIds].filter((id) => !draftNodeIds.has(id));
  const deleteEdgeIds = [...snapshotEdgeIds].filter((id) => !draftEdgeIds.has(id));

  return {
    upsert_nodes: draft.nodes,
    delete_node_ids: deleteNodeIds,
    upsert_edges: draft.edges,
    delete_edge_ids: deleteEdgeIds,
    timeline_updates: draft.timeline,
  };
}

interface KnowledgeMapState {
  snapshot: KnowledgeMapResponse | null;
  draft: KnowledgeMapResponse | null;
  loading: boolean;
  saving: boolean;
  error: string | null;
  selectedNodeId: string | null;
  selectedEdgeId: string | null;
  selectedTimelineId: string | null;
  hoveredNodeId: string | null;
  hoveredTimelineId: string | null;
  load: (projectId: string) => Promise<void>;
  save: (projectId: string) => Promise<void>;
  resetDraft: () => void;
  setSelectedNodeId: (id: string | null) => void;
  setSelectedEdgeId: (id: string | null) => void;
  setSelectedTimelineId: (id: string | null) => void;
  setHoveredNodeId: (id: string | null) => void;
  setHoveredTimelineId: (id: string | null) => void;
  addNode: (nodeType?: KnowledgeNodeType) => void;
  updateNode: (id: string, patch: Partial<KnowledgeNode>) => void;
  removeNode: (id: string) => void;
  addEdge: (source?: string, target?: string) => void;
  updateEdge: (id: string, patch: Partial<KnowledgeEdge>) => void;
  removeEdge: (id: string) => void;
  addTimelineItem: () => void;
  updateTimelineItem: (id: string, patch: Partial<KnowledgeTimelineItem>) => void;
  removeTimelineItem: (id: string) => void;
}

export const useKnowledgeMapStore = create<KnowledgeMapState>((set, get) => ({
  snapshot: null,
  draft: null,
  loading: false,
  saving: false,
  error: null,
  selectedNodeId: null,
  selectedEdgeId: null,
  selectedTimelineId: null,
  hoveredNodeId: null,
  hoveredTimelineId: null,

  async load(projectId: string) {
    set({ loading: true, error: null });
    try {
      const snapshot = await knowledgeMapApi.get(projectId);
      const normalized: KnowledgeMapResponse = {
        nodes: snapshot.nodes ?? [],
        edges: snapshot.edges ?? [],
        timeline: (snapshot.timeline ?? []).sort((a, b) => a.order_index - b.order_index),
        stats: snapshot.stats,
      };
      set({
        snapshot: cloneSnapshot(normalized),
        draft: cloneSnapshot(normalized),
        loading: false,
        selectedNodeId: null,
        selectedEdgeId: null,
        selectedTimelineId: null,
        hoveredNodeId: null,
        hoveredTimelineId: null,
      });
    } catch (error) {
      set({
        loading: false,
        error: error instanceof Error ? error.message : "Failed to load knowledge map",
      });
    }
  },

  async save(projectId: string) {
    const state = get();
    if (!state.snapshot || !state.draft) {
      return;
    }
    set({ saving: true, error: null });
    try {
      const changes = buildChangeSet(state.snapshot, state.draft);
      const next = await knowledgeMapApi.applyChanges(projectId, changes);
      const normalized: KnowledgeMapResponse = {
        nodes: next.nodes ?? [],
        edges: next.edges ?? [],
        timeline: (next.timeline ?? []).sort((a, b) => a.order_index - b.order_index),
        stats: next.stats,
      };
      set({
        snapshot: cloneSnapshot(normalized),
        draft: cloneSnapshot(normalized),
        saving: false,
      });
    } catch (error) {
      set({
        saving: false,
        error: error instanceof Error ? error.message : "Failed to save knowledge map",
      });
    }
  },

  resetDraft() {
    const snapshot = get().snapshot;
    if (!snapshot) {
      return;
    }
    set({
      draft: cloneSnapshot(snapshot),
      selectedNodeId: null,
      selectedEdgeId: null,
      selectedTimelineId: null,
      hoveredNodeId: null,
      hoveredTimelineId: null,
    });
  },

  setSelectedNodeId(id) {
    set({ selectedNodeId: id });
  },
  setSelectedEdgeId(id) {
    set({ selectedEdgeId: id });
  },
  setSelectedTimelineId(id) {
    set({ selectedTimelineId: id });
  },
  setHoveredNodeId(id) {
    set({ hoveredNodeId: id });
  },
  setHoveredTimelineId(id) {
    set({ hoveredTimelineId: id });
  },

  addNode(nodeType = "event") {
    const draft = get().draft;
    if (!draft) {
      return;
    }
    const newNode: KnowledgeNode = {
      id: createId("node"),
      label: "New Node",
      type: nodeType,
      summary: "",
      metadata: {},
    };
    set({
      draft: {
        ...draft,
        nodes: [...draft.nodes, newNode],
      },
      selectedNodeId: newNode.id,
    });
  },

  updateNode(id, patch) {
    const draft = get().draft;
    if (!draft) {
      return;
    }
    set({
      draft: {
        ...draft,
        nodes: draft.nodes.map((node) => (node.id === id ? { ...node, ...patch } : node)),
      },
    });
  },

  removeNode(id) {
    const draft = get().draft;
    if (!draft) {
      return;
    }
    set({
      draft: {
        ...draft,
        nodes: draft.nodes.filter((node) => node.id !== id),
        edges: draft.edges.filter((edge) => edge.source !== id && edge.target !== id),
        timeline: draft.timeline.map((item) =>
          item.event_node_id === id ? { ...item, event_node_id: "" } : item
        ),
      },
      selectedNodeId: get().selectedNodeId === id ? null : get().selectedNodeId,
    });
  },

  addEdge(source = "", target = "") {
    const draft = get().draft;
    if (!draft) {
      return;
    }
    const fallback = draft.nodes[0]?.id ?? "";
    const newEdge: KnowledgeEdge = {
      id: createId("edge"),
      source: source || fallback,
      target: target || fallback,
      type: "related_to",
      label: "",
      metadata: {},
    };
    set({
      draft: {
        ...draft,
        edges: [...draft.edges, newEdge],
      },
      selectedEdgeId: newEdge.id,
    });
  },

  updateEdge(id, patch) {
    const draft = get().draft;
    if (!draft) {
      return;
    }
    set({
      draft: {
        ...draft,
        edges: draft.edges.map((edge) => (edge.id === id ? { ...edge, ...patch } : edge)),
      },
    });
  },

  removeEdge(id) {
    const draft = get().draft;
    if (!draft) {
      return;
    }
    set({
      draft: {
        ...draft,
        edges: draft.edges.filter((edge) => edge.id !== id),
      },
      selectedEdgeId: get().selectedEdgeId === id ? null : get().selectedEdgeId,
    });
  },

  addTimelineItem() {
    const draft = get().draft;
    if (!draft) {
      return;
    }
    const nextOrder =
      draft.timeline.reduce((maxOrder, item) => Math.max(maxOrder, item.order_index), -1) + 1;
    const newItem: KnowledgeTimelineItem = {
      id: createId("timeline"),
      label: "New Event",
      description: "",
      order_index: nextOrder,
      event_node_id: "",
      metadata: {},
    };
    set({
      draft: {
        ...draft,
        timeline: [...draft.timeline, newItem].sort((a, b) => a.order_index - b.order_index),
      },
      selectedTimelineId: newItem.id,
    });
  },

  updateTimelineItem(id, patch) {
    const draft = get().draft;
    if (!draft) {
      return;
    }
    set({
      draft: {
        ...draft,
        timeline: draft.timeline
          .map((item) => (item.id === id ? { ...item, ...patch } : item))
          .sort((a, b) => a.order_index - b.order_index),
      },
    });
  },

  removeTimelineItem(id) {
    const draft = get().draft;
    if (!draft) {
      return;
    }
    set({
      draft: {
        ...draft,
        timeline: draft.timeline.filter((item) => item.id !== id),
      },
      selectedTimelineId: get().selectedTimelineId === id ? null : get().selectedTimelineId,
    });
  },
}));

