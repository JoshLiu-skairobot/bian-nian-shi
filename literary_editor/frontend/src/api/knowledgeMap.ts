import { api } from "./client";

export type KnowledgeNodeType =
  | "character"
  | "event"
  | "world_concept"
  | "chapter"
  | "chapter_fact"
  | "review";

export interface KnowledgeNode {
  id: string;
  label: string;
  type: KnowledgeNodeType;
  summary?: string;
  metadata?: Record<string, unknown>;
  x?: number;
  y?: number;
}

export interface KnowledgeEdge {
  id: string;
  source: string;
  target: string;
  type: string;
  label?: string;
  weight?: number;
  metadata?: Record<string, unknown>;
}

export interface KnowledgeTimelineItem {
  id: string;
  label: string;
  description?: string;
  order_index: number;
  time_label?: string;
  event_node_id?: string;
  metadata?: Record<string, unknown>;
}

export interface KnowledgeMapStats {
  node_count?: number;
  edge_count?: number;
  event_count?: number;
  character_count?: number;
}

export interface KnowledgeMapResponse {
  nodes: KnowledgeNode[];
  edges: KnowledgeEdge[];
  timeline: KnowledgeTimelineItem[];
  stats?: KnowledgeMapStats;
}

interface KnowledgeMapWrappedResponse {
  ok?: boolean;
  snapshot?: KnowledgeMapResponse;
  warnings?: string[];
}

export interface KnowledgeMapChangeSet {
  upsert_nodes: KnowledgeNode[];
  delete_node_ids: string[];
  upsert_edges: KnowledgeEdge[];
  delete_edge_ids: string[];
  timeline_updates: KnowledgeTimelineItem[];
}

export const knowledgeMapApi = {
  get: (projectId: string) =>
    api.get<KnowledgeMapResponse>(`/projects/${projectId}/knowledge-map`),
  async applyChanges(projectId: string, changes: KnowledgeMapChangeSet) {
    const response = await api.post<KnowledgeMapResponse | KnowledgeMapWrappedResponse>(
      `/projects/${projectId}/knowledge-map/changes`,
      changes
    );
    if ("snapshot" in response && response.snapshot) {
      return response.snapshot;
    }
    return response as KnowledgeMapResponse;
  },
};
