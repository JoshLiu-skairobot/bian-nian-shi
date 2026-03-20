// Project
export interface Project {
  id: string;
  title: string;
  genre: string;
  synopsis: string;
  viking_uri: string;
  created_at: string;
  updated_at: string;
  chapter_count: number;
}

export interface ProjectCreate {
  title: string;
  genre?: string;
  synopsis?: string;
}

// Chapter
export interface Chapter {
  id: string;
  project_id: string;
  title: string;
  order_index: number;
  ov_uri: string;
  content_json: string;
  content_text: string;
  word_count: number;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ChapterCreate {
  title: string;
  content_json?: string;
  content_text?: string;
}

export interface ChapterUpdate {
  title?: string;
  content_json?: string;
  content_text?: string;
  status?: string;
}

// Character
export interface Character {
  id: string;
  project_id: string;
  name: string;
  ov_uri: string;
  aliases: string;
  description: string;
  personality: string;
  background: string;
  relationships: string;
  portrait_url: string;
  created_at: string;
  updated_at: string;
}

export interface CharacterCreate {
  name: string;
  aliases?: string;
  description?: string;
  personality?: string;
  background?: string;
  relationships?: string;
  portrait_url?: string;
}

// Timeline
export interface TimelineEvent {
  id: string;
  project_id: string;
  label: string;
  ov_uri: string;
  description: string;
  character_ids: string;
  chapter_id: string;
  order_index: number;
  created_at: string;
}

export interface TimelineEventCreate {
  label: string;
  description?: string;
  character_ids?: string;
  chapter_id?: string;
}

// Chat
export type ChatConnectionState = "connecting" | "connected" | "retrying" | "error";

export interface ChatMessage {
  id: string;
  project_id: string;
  chapter_id?: string;
  role: "user" | "assistant";
  content: string;
  context_sources: string;
  created_at: string;
}

// WebSocket messages
export interface WsStreamStart {
  type: "stream_start";
  message_id: string;
}

export interface WsStreamChunk {
  type: "stream_chunk";
  message_id: string;
  content: string;
}

export interface WsStreamEnd {
  type: "stream_end";
  message_id: string;
}

export type WsMessage = WsStreamStart | WsStreamChunk | WsStreamEnd;

// World
export interface WorldData {
  geography: string;
  magic_system: string;
  politics: string;
  technology: string;
  customs: string;
  history: string;
  other: string;
}

// Editor Review
export interface ReviewIssue {
  id?: string;
  type: string;
  severity: string;
  claim_text: string;
  text_position: number[];
  conflicting_fact: string;
  source: string;
  explanation: string;
  suggestion: string;
}

export interface ExtractedClaim {
  id?: string;
  type: string;
  claim_text: string;
  text_position: number[];
  entity_name?: string;
  related_entities?: string[];
  source?: string;
  explanation?: string;
  metadata?: Record<string, unknown>;
}

export interface EditorReview {
  id: string;
  chapter_id: string;
  issues: ReviewIssue[] | string;
  summary: string;
  extracted_claims: ExtractedClaim[] | string;
  created_at: string;
  writeback_confirmed_at?: string;
}

export interface ReviewHistoryResponse {
  reviews: EditorReview[];
}

export interface ReviewStartedEvent {
  type: "review_started";
  chapter_id: string;
}

export interface ReviewStageEvent {
  type: "review_stage";
  stage: string;
  message: string;
}

export interface ReviewResultEvent {
  type: "review_result";
  review: EditorReview;
}

export interface ReviewCompleteEvent {
  type: "review_complete";
  review_id: string;
}

export interface ReviewErrorEvent {
  type: "review_error";
  error: string;
}

export type ReviewWsEvent =
  | ReviewStartedEvent
  | ReviewStageEvent
  | ReviewResultEvent
  | ReviewCompleteEvent
  | ReviewErrorEvent;

export interface KnowledgeNode {
  id: string;
  ov_uri: string;
  type: "character" | "event" | "world_concept" | "chapter" | "chapter_fact" | "review";
  label: string;
  summary: string;
  chapter_id: string;
  metadata: Record<string, unknown>;
}

export interface KnowledgeEdge {
  id: string;
  source: string;
  target: string;
  type: string;
  label: string;
  reason: string;
  metadata: Record<string, unknown>;
}

export interface KnowledgeTimelineItem {
  id: string;
  label: string;
  description: string;
  chapter_id: string;
  event_node_id: string;
  node_ids: string[];
  order_index: number;
}

export interface KnowledgeMapResponse {
  nodes: KnowledgeNode[];
  edges: KnowledgeEdge[];
  timeline: KnowledgeTimelineItem[];
  stats: Record<string, unknown>;
}

export interface KnowledgeMapChangeSet {
  upsert_nodes: KnowledgeNode[];
  delete_node_ids: string[];
  upsert_edges: KnowledgeEdge[];
  delete_edge_ids: string[];
  timeline_updates: KnowledgeTimelineItem[];
}

// Config
export interface ServiceEndpoints {
  llm_api_base: string;
  llm_model: string;
  llm_provider: string;
  embedding_api_base: string;
  embedding_model: string;
  embedding_provider: string;
  vlm_api_base: string;
  vlm_model: string;
  comfyui_api_base: string;
  comfyui_enabled: boolean;
}
