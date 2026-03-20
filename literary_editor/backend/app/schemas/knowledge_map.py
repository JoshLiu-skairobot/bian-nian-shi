from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


KnowledgeNodeType = Literal["character", "event", "world_concept", "chapter", "chapter_fact", "review"]


class KnowledgeNode(BaseModel):
    id: str
    ov_uri: str = ""
    type: KnowledgeNodeType
    label: str
    summary: str = ""
    chapter_id: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)


class KnowledgeEdge(BaseModel):
    id: str
    source: str
    target: str
    type: str
    label: str = ""
    reason: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)


class KnowledgeTimelineItem(BaseModel):
    id: str
    label: str
    description: str = ""
    chapter_id: str = ""
    event_node_id: str = ""
    node_ids: List[str] = Field(default_factory=list)
    order_index: int = 0


class KnowledgeMapResponse(BaseModel):
    nodes: List[KnowledgeNode] = Field(default_factory=list)
    edges: List[KnowledgeEdge] = Field(default_factory=list)
    timeline: List[KnowledgeTimelineItem] = Field(default_factory=list)
    stats: Dict[str, Any] = Field(default_factory=dict)


class KnowledgeMapChangeSet(BaseModel):
    upsert_nodes: List[KnowledgeNode] = Field(default_factory=list)
    delete_node_ids: List[str] = Field(default_factory=list)
    upsert_edges: List[KnowledgeEdge] = Field(default_factory=list)
    delete_edge_ids: List[str] = Field(default_factory=list)
    timeline_updates: List[KnowledgeTimelineItem] = Field(default_factory=list)


class KnowledgeMapChangeResponse(BaseModel):
    ok: bool = True
    snapshot: KnowledgeMapResponse
    warnings: List[str] = Field(default_factory=list)
