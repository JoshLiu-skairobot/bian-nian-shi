"""Knowledge map endpoints backed by OpenViking with SQLite fallback."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List

from fastapi import APIRouter

from ..database import get_db
from ..schemas.knowledge_map import (
    KnowledgeEdge,
    KnowledgeMapChangeResponse,
    KnowledgeMapChangeSet,
    KnowledgeMapResponse,
    KnowledgeNode,
    KnowledgeTimelineItem,
)
from ..services.knowledge_sync import apply_knowledge_changes, get_knowledge_map
from ..services.timed_sync import run_timed_sync

router = APIRouter(prefix="/api/v1/projects/{project_id}/knowledge-map", tags=["knowledge-map"])
logger = logging.getLogger(__name__)
ALLOWED_NODE_TYPES = {
    "character",
    "event",
    "world_concept",
    "chapter",
    "chapter_fact",
    "review",
}
READ_TIMEOUT_SECONDS = 0.2
WRITE_TIMEOUT_SECONDS = 0.05
UPDATE_READ_TIMEOUT_SECONDS = 0.05


def _infer_node_type(node: Dict[str, Any]) -> str:
    raw_type = str(node.get("type", "") or "").lower()
    if raw_type in ALLOWED_NODE_TYPES:
        return "chapter_fact" if raw_type == "fact" else raw_type

    uri = str(node.get("uri", "") or node.get("ov_uri", "") or "")
    if "/characters/" in uri:
        return "character"
    if "/events/" in uri:
        return "event"
    if "/world/" in uri:
        return "world_concept"
    if "/chapters/" in uri:
        return "chapter"
    if "/reviews/" in uri:
        return "review"
    if "/facts/" in uri:
        return "chapter_fact"
    return "chapter_fact"


def _node_id_from_ref(raw: Any, node_lookup: Dict[str, Dict[str, Any]]) -> str:
    if isinstance(raw, dict):
        uri = raw.get("uri")
        if uri:
            for node_id, info in node_lookup.items():
                if info.get("ov_uri") == uri:
                    return node_id
        nid = raw.get("id")
        if nid:
            return str(nid)
    if isinstance(raw, str):
        if raw in node_lookup:
            return raw
        for node_id, info in node_lookup.items():
            if info.get("ov_uri") == raw:
                return node_id
        return raw
    return ""


def _fallback_snapshot(project_id: str) -> KnowledgeMapResponse:
    nodes: List[KnowledgeNode] = []
    edges: List[KnowledgeEdge] = []
    timeline: List[KnowledgeTimelineItem] = []

    with get_db() as conn:
        characters = conn.execute(
            "SELECT id, ov_uri, name, description, personality, relationships FROM characters WHERE project_id = ? ORDER BY name",
            (project_id,),
        ).fetchall()
        for row in characters:
            nodes.append(
                KnowledgeNode(
                    id=row["id"],
                    ov_uri=row["ov_uri"],
                    type="character",
                    label=row["name"],
                    summary=(row["description"] or row["personality"] or "")[:200],
                )
            )
            try:
                rels = json.loads(row["relationships"] or "[]")
            except json.JSONDecodeError:
                rels = []
            if isinstance(rels, list):
                for idx, rel in enumerate(rels):
                    if not isinstance(rel, dict):
                        continue
                    target = rel.get("target_id") or rel.get("target") or ""
                    if not target:
                        continue
                    edges.append(
                        KnowledgeEdge(
                            id=f"{row['id']}-rel-{idx}",
                            source=row["id"],
                            target=target,
                            type=rel.get("relation", "related_to"),
                            label=rel.get("relation", ""),
                            reason=rel.get("description", ""),
                        )
                    )

        events = conn.execute(
            "SELECT id, ov_uri, label, description, chapter_id, order_index, character_ids FROM timeline_events WHERE project_id = ? ORDER BY order_index",
            (project_id,),
        ).fetchall()
        for row in events:
            nodes.append(
                KnowledgeNode(
                    id=row["id"],
                    ov_uri=row["ov_uri"],
                    type="event",
                    label=row["label"],
                    summary=(row["description"] or "")[:200],
                    chapter_id=row["chapter_id"] or "",
                )
            )
            char_ids = []
            try:
                char_ids = json.loads(row["character_ids"] or "[]")
            except json.JSONDecodeError:
                pass
            if isinstance(char_ids, list):
                for cid in char_ids:
                    edges.append(
                        KnowledgeEdge(
                            id=f"{row['id']}-participates-{cid}",
                            source=cid,
                            target=row["id"],
                            type="participates_in",
                            label="participates_in",
                        )
                    )
            timeline.append(
                KnowledgeTimelineItem(
                    id=row["id"],
                    label=row["label"],
                    description=(row["description"] or "")[:200],
                    chapter_id=row["chapter_id"] or "",
                    event_node_id=row["id"],
                    node_ids=[row["id"]] + (char_ids if isinstance(char_ids, list) else []),
                    order_index=row["order_index"],
                )
            )

        world_row = conn.execute(
            "SELECT content_text FROM chapters WHERE project_id = ? AND title = '__world_building__'",
            (project_id,),
        ).fetchone()
        if world_row and world_row["content_text"]:
            try:
                world = json.loads(world_row["content_text"])
            except json.JSONDecodeError:
                world = {}
            if isinstance(world, dict):
                for key, value in world.items():
                    if not value:
                        continue
                    nodes.append(
                        KnowledgeNode(
                            id=f"world-{key}",
                            type="world_concept",
                            label=key,
                            summary=str(value)[:240],
                            metadata={"section": key},
                        )
                    )

        projected_edges = conn.execute(
            """
            SELECT id, source_id, target_id, type, label, reason, metadata
            FROM knowledge_map_edges
            WHERE project_id = ?
            ORDER BY updated_at, created_at
            """,
            (project_id,),
        ).fetchall()
        for row in projected_edges:
            try:
                metadata = json.loads(row["metadata"] or "{}")
            except json.JSONDecodeError:
                metadata = {}
            edges.append(
                KnowledgeEdge(
                    id=row["id"],
                    source=row["source_id"],
                    target=row["target_id"],
                    type=row["type"] or "related_to",
                    label=row["label"] or row["type"] or "related_to",
                    reason=row["reason"] or "",
                    metadata=metadata if isinstance(metadata, dict) else {},
                )
            )

    deduped_edges: Dict[str, KnowledgeEdge] = {}
    for edge in edges:
        deduped_edges[edge.id] = edge
    edges = list(deduped_edges.values())

    return KnowledgeMapResponse(
        nodes=nodes,
        edges=edges,
        timeline=timeline,
        stats={
            "node_count": len(nodes),
            "edge_count": len(edges),
            "timeline_count": len(timeline),
        },
    )


def _project_edges(
    project_id: str,
    upsert_edges: List[Dict[str, Any]],
    delete_edge_ids: List[str],
    node_lookup: Dict[str, Dict[str, Any]],
):
    if not upsert_edges and not delete_edge_ids:
        return

    with get_db() as conn:
        if delete_edge_ids:
            placeholders = ", ".join("?" for _ in delete_edge_ids)
            conn.execute(
                f"DELETE FROM knowledge_map_edges WHERE project_id = ? AND id IN ({placeholders})",
                (project_id, *delete_edge_ids),
            )

        for edge in upsert_edges:
            edge_id = str(edge.get("id") or "").strip()
            source_id = str(edge.get("source") or "").strip()
            target_id = str(edge.get("target") or "").strip()
            if not edge_id or not source_id or not target_id:
                continue
            source_info = node_lookup.get(source_id, {})
            target_info = node_lookup.get(target_id, {})
            conn.execute(
                """
                INSERT INTO knowledge_map_edges (
                    id, project_id, source_id, target_id, source_ov_uri, target_ov_uri,
                    type, label, reason, metadata, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO UPDATE SET
                    project_id = excluded.project_id,
                    source_id = excluded.source_id,
                    target_id = excluded.target_id,
                    source_ov_uri = excluded.source_ov_uri,
                    target_ov_uri = excluded.target_ov_uri,
                    type = excluded.type,
                    label = excluded.label,
                    reason = excluded.reason,
                    metadata = excluded.metadata,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    edge_id,
                    project_id,
                    source_id,
                    target_id,
                    source_info.get("ov_uri", ""),
                    target_info.get("ov_uri", ""),
                    edge.get("type", "related_to"),
                    edge.get("label", "") or edge.get("type", "related_to"),
                    edge.get("reason", ""),
                    json.dumps(edge.get("metadata", {}) or {}, ensure_ascii=False),
                ),
            )


def _normalize_snapshot(snapshot: Dict[str, Any]) -> KnowledgeMapResponse:
    raw_nodes = snapshot.get("nodes", []) if isinstance(snapshot, dict) else []
    raw_edges = snapshot.get("edges", []) if isinstance(snapshot, dict) else []
    raw_timeline = snapshot.get("timeline", []) if isinstance(snapshot, dict) else []

    nodes: List[KnowledgeNode] = []
    node_lookup: Dict[str, Dict[str, Any]] = {}
    unknown_count = 0
    for node in raw_nodes:
        if not isinstance(node, dict):
            continue
        node_id = str(node.get("id") or node.get("uri") or "")
        if not node_id:
            continue
        node_type = _infer_node_type(node)
        if "unknown" in str(node.get("type", "")).lower():
            unknown_count += 1
        ov_uri = node.get("uri", "") or node.get("ov_uri", "")
        node_lookup[node_id] = {"type": node_type, "ov_uri": ov_uri}
        nodes.append(
            KnowledgeNode(
                id=node_id,
                ov_uri=ov_uri,
                type=node_type,
                label=node.get("title") or node.get("label") or node_id,
                summary=node.get("body") or node.get("summary") or "",
                chapter_id=str(node.get("metadata", {}).get("chapter_id", "")),
                metadata=node.get("metadata", {}),
            )
        )
    if unknown_count:
        logger.warning("knowledge map emitted %d unknown node types; inferred fallbacks applied", unknown_count)

    edges: List[KnowledgeEdge] = []
    for edge in raw_edges:
        if not isinstance(edge, dict):
            continue
        source = _node_id_from_ref(edge.get("from_uri") or edge.get("from"), node_lookup)
        target = _node_id_from_ref(edge.get("to_uri") or edge.get("to"), node_lookup)
        if not source or not target:
            continue
        edges.append(
            KnowledgeEdge(
                id=str(edge.get("id") or f"{source}->{target}:{edge.get('type', 'related_to')}"),
                source=source,
                target=target,
                type=edge.get("type", "related_to"),
                label=edge.get("label", "") or edge.get("type", "related_to"),
                reason=edge.get("reason", ""),
                metadata=edge.get("metadata", {}) or {},
            )
        )
    timeline = [
        KnowledgeTimelineItem(
            id=str(item.get("id") or item.get("uri") or ""),
            label=item.get("title") or item.get("label") or item.get("id") or "Event",
            description=item.get("body") or item.get("summary") or "",
            chapter_id=str(item.get("metadata", {}).get("chapter_id", "")),
            event_node_id=str(item.get("id") or item.get("uri") or ""),
            node_ids=[str(item.get("id") or item.get("uri") or "")],
            order_index=int(item.get("metadata", {}).get("order_index", idx)),
        )
        for idx, item in enumerate(raw_timeline)
        if isinstance(item, dict)
    ]
    return KnowledgeMapResponse(
        nodes=nodes,
        edges=edges,
        timeline=timeline,
        stats=snapshot.get("stats", {}) if isinstance(snapshot, dict) else {},
    )


def _normalize_node_ref(raw: Any, node_lookup: Dict[str, Dict[str, Any]]) -> Any:
    def _normalize_type(value: str) -> str:
        return "fact" if value == "chapter_fact" else value

    if isinstance(raw, dict):
        if raw.get("uri"):
            return {"uri": raw["uri"]}
        raw_id = str(raw.get("id") or "")
        if raw_id and raw_id in node_lookup:
            known = node_lookup[raw_id]
            return {
                "id": raw_id,
                "type": _normalize_type(known.get("type", raw.get("type", "chapter_fact"))),
                "uri": known.get("ov_uri", ""),
            }
        return raw
    raw_id = str(raw or "")
    if not raw_id:
        return raw
    known = node_lookup.get(raw_id)
    if known:
        return {
            "id": raw_id,
            "type": _normalize_type(known.get("type", "chapter_fact")),
            "uri": known.get("ov_uri", ""),
        }
    return {"id": raw_id, "type": "fact"}


@router.get("", response_model=KnowledgeMapResponse)
def read_knowledge_map(project_id: str):
    snapshot = run_timed_sync(
        operation_name=f"knowledge map fetch for {project_id}",
        sync_fn=get_knowledge_map,
        logger=logger,
        timeout_seconds=READ_TIMEOUT_SECONDS,
        args=(project_id,),
    )
    if snapshot:
        return _normalize_snapshot(snapshot)
    logger.warning("knowledge map fetch falling back to sqlite snapshot for %s", project_id)
    return _fallback_snapshot(project_id)


def _load_existing_snapshot(project_id: str) -> KnowledgeMapResponse:
    snapshot = run_timed_sync(
        operation_name=f"knowledge map existing snapshot for {project_id}",
        sync_fn=get_knowledge_map,
        logger=logger,
        timeout_seconds=UPDATE_READ_TIMEOUT_SECONDS,
        args=(project_id,),
    )
    if snapshot:
        return _normalize_snapshot(snapshot)
    logger.warning(
        "knowledge map update using sqlite fallback snapshot for %s because initial snapshot was unavailable",
        project_id,
    )
    return _fallback_snapshot(project_id)


@router.post("/changes", response_model=KnowledgeMapChangeResponse)
def update_knowledge_map(project_id: str, change_set: KnowledgeMapChangeSet):
    raw_change_set = change_set.model_dump()
    existing_snapshot = _load_existing_snapshot(project_id)
    node_lookup: Dict[str, Dict[str, Any]] = {
        node.id: {"type": node.type, "ov_uri": node.ov_uri}
        for node in existing_snapshot.nodes
    }
    for node in raw_change_set.get("upsert_nodes", []):
        node_id = str(node.get("id") or "")
        if node_id:
            node_lookup[node_id] = {
                "type": node.get("type", "chapter_fact"),
                "ov_uri": node.get("ov_uri", ""),
            }

    _project_edges(
        project_id=project_id,
        upsert_edges=raw_change_set.get("upsert_edges", []),
        delete_edge_ids=raw_change_set.get("delete_edge_ids", []),
        node_lookup=node_lookup,
    )

    raw_change_set["upsert_nodes"] = [
        {
            **node,
            "type": "fact" if node.get("type") == "chapter_fact" else node.get("type", "chapter_fact"),
            "title": node.get("label", ""),
            "body": node.get("summary", ""),
        }
        for node in raw_change_set.get("upsert_nodes", [])
    ]
    raw_change_set["upsert_edges"] = [
        {
            **edge,
            "from": _normalize_node_ref(edge.get("source", ""), node_lookup),
            "to": _normalize_node_ref(edge.get("target", ""), node_lookup),
        }
        for edge in raw_change_set.get("upsert_edges", [])
    ]
    for edge in raw_change_set["upsert_edges"]:
        logger.info(
            "knowledge map edge upsert %s: %s -> %s",
            edge.get("id", ""),
            edge.get("from", {}),
            edge.get("to", {}),
        )
    existing_edges = {edge.id: edge for edge in existing_snapshot.edges}
    raw_change_set["delete_edge_ids"] = [
        {
            "from": _normalize_node_ref(existing_edges[edge_id].source, node_lookup),
            "to": _normalize_node_ref(existing_edges[edge_id].target, node_lookup),
        }
        for edge_id in raw_change_set.get("delete_edge_ids", [])
        if edge_id in existing_edges
    ]
    for edge in raw_change_set["delete_edge_ids"]:
        logger.info("knowledge map edge delete: %s -> %s", edge.get("from", {}), edge.get("to", {}))
    raw_change_set["delete_node_ids"] = [
        _normalize_node_ref(node_id, node_lookup)
        for node_id in raw_change_set.get("delete_node_ids", [])
    ]
    result = run_timed_sync(
        operation_name=f"knowledge map update for {project_id}",
        sync_fn=apply_knowledge_changes,
        logger=logger,
        timeout_seconds=WRITE_TIMEOUT_SECONDS,
        args=(project_id, raw_change_set),
    )
    if not result:
        logger.warning("knowledge map update falling back to sqlite snapshot for %s", project_id)
        return KnowledgeMapChangeResponse(
            ok=True,
            snapshot=_fallback_snapshot(project_id),
            warnings=["knowledge_service_unavailable"],
        )
    snapshot = None
    warnings = []
    if isinstance(result, dict):
        if "snapshot" in result:
            snapshot = result.get("snapshot")
            warnings = result.get("warnings", [])
        elif "nodes" in result or "timeline" in result or "edges" in result:
            snapshot = result
    if snapshot:
        merged_snapshot = dict(snapshot)
        if not merged_snapshot.get("nodes"):
            merged_snapshot["nodes"] = [node.model_dump() for node in existing_snapshot.nodes]
        return KnowledgeMapChangeResponse(
            ok=True,
            snapshot=_normalize_snapshot(merged_snapshot),
            warnings=warnings,
        )
    return KnowledgeMapChangeResponse(
        ok=True,
        snapshot=_fallback_snapshot(project_id),
        warnings=["knowledge_service_unavailable"],
    )
