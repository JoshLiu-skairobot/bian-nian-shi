"""
Knowledge Graph Service - project-scoped OpenViking knowledge operations.

This service provides:
- Stable project namespace helpers
- Node/edge upsert helpers
- Knowledge-map snapshot assembly
- Review writeback (review + extracted facts)
"""

from __future__ import annotations

import hashlib
import json
import threading
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple


NODE_TYPE_TO_NAMESPACE: Dict[str, str] = {
    "character": "characters",
    "event": "events",
    "world_concept": "world",
    "chapter": "chapters",
    "review": "reviews",
    "fact": "facts",
}

RELATION_SEPARATOR = "::"


class KnowledgeGraphService:
    """Reusable OpenViking knowledge service for project-scoped graph operations."""

    def __init__(
        self,
        config_path: str,
        data_path: str,
        client_getter: Optional[Callable[[], Any]] = None,
    ):
        self.config_path = config_path
        self.data_path = data_path
        self._client_getter = client_getter
        self._client = None
        self._client_lock = threading.Lock()
        self._owns_client = client_getter is None

    def _get_client(self):
        if self._client_getter is not None:
            return self._client_getter()

        if self._client is not None:
            return self._client

        with self._client_lock:
            if self._client is not None:
                return self._client
            import openviking as ov
            from openviking_cli.utils.config.open_viking_config import OpenVikingConfig

            with open(self.config_path, "r", encoding="utf-8") as f:
                config_dict = json.load(f)
            config = OpenVikingConfig.from_dict(config_dict)
            self._client = ov.SyncOpenViking(path=self.data_path, config=config)
            self._client.initialize()
        return self._client

    def close(self):
        if self._owns_client and self._client is not None:
            self._client.close()
            self._client = None

    @staticmethod
    def project_root_uri(project_id: str) -> str:
        return f"viking://resources/novels/{project_id}"

    @classmethod
    def namespace_uri(cls, project_id: str, namespace: str) -> str:
        namespace = namespace.strip("/")
        return f"{cls.project_root_uri(project_id)}/{namespace}"

    def ensure_project_namespace(self, project_id: str) -> Dict[str, str]:
        root = self.project_root_uri(project_id)
        self._ensure_dir(root)

        created: Dict[str, str] = {"root": root}
        for namespace in sorted(set(NODE_TYPE_TO_NAMESPACE.values())):
            uri = self.namespace_uri(project_id, namespace)
            self._ensure_dir(uri)
            created[namespace] = uri
        return created

    def _ensure_dir(self, uri: str):
        client = self._get_client()
        try:
            client.mkdir(uri)
        except Exception:
            # Directory probably exists; verify cheaply.
            try:
                client.stat(uri)
            except Exception:
                # As a fallback, try listing parent to trigger path creation side-effects.
                parent = uri.rsplit("/", 1)[0]
                if parent:
                    client.mkdir(parent)
                    client.mkdir(uri)

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _slug(value: str) -> str:
        normalized = "".join(ch.lower() if ch.isalnum() else "-" for ch in value.strip())
        while "--" in normalized:
            normalized = normalized.replace("--", "-")
        normalized = normalized.strip("-")
        return normalized or "node"

    @staticmethod
    def _entry_uri(entry: Any) -> str:
        if isinstance(entry, str):
            return entry
        if isinstance(entry, dict):
            return (
                entry.get("uri")
                or entry.get("resource_uri")
                or entry.get("path")
                or ""
            )
        return getattr(entry, "uri", "") or getattr(entry, "path", "")

    def _node_uri(self, project_id: str, node_type: str, node_id: str) -> str:
        if node_type not in NODE_TYPE_TO_NAMESPACE:
            raise ValueError(f"Unsupported node_type: {node_type}")
        namespace = NODE_TYPE_TO_NAMESPACE[node_type]
        safe_id = self._slug(node_id)
        return f"{self.namespace_uri(project_id, namespace)}/{safe_id}.json"

    @staticmethod
    def _make_relation_reason(edge_type: str, reason: str = "") -> str:
        edge_type = (edge_type or "related_to").strip() or "related_to"
        reason = (reason or "").strip()
        return f"{edge_type}{RELATION_SEPARATOR}{reason}" if reason else edge_type

    @staticmethod
    def _parse_relation_reason(reason: str) -> Tuple[str, str]:
        raw = (reason or "").strip()
        if not raw:
            return "related_to", ""
        if RELATION_SEPARATOR in raw:
            left, right = raw.split(RELATION_SEPARATOR, 1)
            return left.strip() or "related_to", right.strip()
        return raw, ""

    def _upsert_resource_json(self, target_uri: str, payload: Dict[str, Any]) -> str:
        client = self._get_client()
        parent_uri = target_uri.rsplit("/", 1)[0]
        self._ensure_dir(parent_uri)

        # Upsert via remove+recreate because SyncOpenViking has no direct write API.
        try:
            client.rm(target_uri, recursive=False)
        except Exception:
            pass

        filename = target_uri.rsplit("/", 1)[-1]
        content = json.dumps(payload, ensure_ascii=False, indent=2)

        temp_path = ""
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                suffix=f"_{filename}",
                delete=False,
            ) as tmp:
                tmp.write(content)
                temp_path = tmp.name

            result = client.add_resource(
                path=temp_path,
                parent=parent_uri,
                wait=True,
                build_index=True,
                summarize=False,
            )
            created_uri = (result or {}).get("root_uri", "")
            if created_uri and created_uri != target_uri:
                try:
                    client.rm(target_uri, recursive=False)
                except Exception:
                    pass
                client.mv(created_uri, target_uri)
        finally:
            if temp_path:
                try:
                    Path(temp_path).unlink(missing_ok=True)
                except Exception:
                    pass

        return target_uri

    def upsert_node(
        self,
        project_id: str,
        node_type: str,
        node_id: str,
        title: str = "",
        body: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        self.ensure_project_namespace(project_id)
        uri = self._node_uri(project_id, node_type, node_id)

        payload = {
            "id": node_id,
            "type": node_type,
            "title": title or node_id,
            "body": body or "",
            "metadata": metadata or {},
            "project_id": project_id,
            "updated_at": self._now_iso(),
        }
        self._upsert_resource_json(uri, payload)
        payload["uri"] = uri
        return payload

    def upsert_character(self, project_id: str, character_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.upsert_node(
            project_id=project_id,
            node_type="character",
            node_id=character_id,
            title=payload.get("name", ""),
            body=payload.get("description", ""),
            metadata=payload,
        )

    def sync_character(self, project_id: str, character_dict: Dict[str, Any]) -> Dict[str, Any]:
        character_id = str(character_dict.get("id") or character_dict.get("name") or "")
        if not character_id:
            raise ValueError("sync_character requires character_dict.id or character_dict.name")
        return self.upsert_character(project_id=project_id, character_id=character_id, payload=character_dict)

    def upsert_event(self, project_id: str, event_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.upsert_node(
            project_id=project_id,
            node_type="event",
            node_id=event_id,
            title=payload.get("label", ""),
            body=payload.get("description", ""),
            metadata=payload,
        )

    def sync_timeline_event(self, project_id: str, event_dict: Dict[str, Any]) -> Dict[str, Any]:
        event_id = str(event_dict.get("id") or event_dict.get("label") or "")
        if not event_id:
            raise ValueError("sync_timeline_event requires event_dict.id or event_dict.label")
        return self.upsert_event(project_id=project_id, event_id=event_id, payload=event_dict)

    def upsert_world(self, project_id: str, world_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.upsert_node(
            project_id=project_id,
            node_type="world_concept",
            node_id=world_id,
            title=payload.get("title", world_id),
            body=payload.get("content", ""),
            metadata=payload,
        )

    def sync_world(self, project_id: str, world_dict: Dict[str, Any]) -> Dict[str, Any]:
        world_id = str(world_dict.get("id") or world_dict.get("title") or "world")
        return self.upsert_world(project_id=project_id, world_id=world_id, payload=world_dict)

    def upsert_chapter(self, project_id: str, chapter_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.upsert_node(
            project_id=project_id,
            node_type="chapter",
            node_id=chapter_id,
            title=payload.get("title", chapter_id),
            body=payload.get("content_text", ""),
            metadata=payload,
        )

    def sync_chapter(self, project_id: str, chapter_dict: Dict[str, Any]) -> Dict[str, Any]:
        chapter_id = str(chapter_dict.get("id") or chapter_dict.get("title") or "")
        if not chapter_id:
            raise ValueError("sync_chapter requires chapter_dict.id or chapter_dict.title")
        return self.upsert_chapter(project_id=project_id, chapter_id=chapter_id, payload=chapter_dict)

    def upsert_review(self, project_id: str, review_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.upsert_node(
            project_id=project_id,
            node_type="review",
            node_id=review_id,
            title=payload.get("summary", "review"),
            body=payload.get("summary", ""),
            metadata=payload,
        )

    def upsert_fact(self, project_id: str, fact_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        title = payload.get("claim_text") or payload.get("title") or fact_id
        body = payload.get("explanation") or payload.get("content") or payload.get("claim_text", "")
        return self.upsert_node(
            project_id=project_id,
            node_type="fact",
            node_id=fact_id,
            title=title,
            body=body,
            metadata=payload,
        )

    def delete_node(self, uri: str):
        client = self._get_client()
        try:
            client.rm(uri, recursive=False)
        except Exception:
            pass

    def link_nodes(
        self,
        from_uri: str,
        to_uris: Sequence[str],
        edge_type: str = "related_to",
        reason: str = "",
    ) -> List[Dict[str, Any]]:
        client = self._get_client()
        links = [u for u in to_uris if u]
        if not links:
            return []

        relation_reason = self._make_relation_reason(edge_type=edge_type, reason=reason)
        client.link(from_uri, links, reason=relation_reason)
        return [
            {
                "from_uri": from_uri,
                "to_uri": uri,
                "type": edge_type,
                "reason": reason,
            }
            for uri in links
        ]

    def unlink_nodes(self, from_uri: str, to_uris: Sequence[str]) -> int:
        client = self._get_client()
        removed = 0
        for uri in [u for u in to_uris if u]:
            try:
                client.unlink(from_uri, uri)
                removed += 1
            except Exception:
                continue
        return removed

    def _read_node(self, uri: str) -> Dict[str, Any]:
        client = self._get_client()
        try:
            raw = client.read(uri)
        except Exception:
            return {
                "id": uri.rsplit("/", 1)[-1].replace(".json", ""),
                "type": "unknown",
                "title": uri,
                "body": "",
                "metadata": {},
                "uri": uri,
            }

        parsed: Dict[str, Any]
        try:
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                parsed = {"body": raw}
        except Exception:
            parsed = {"body": raw}

        parsed.setdefault("id", uri.rsplit("/", 1)[-1].replace(".json", ""))
        parsed.setdefault("type", "unknown")
        parsed.setdefault("title", parsed.get("id", uri))
        parsed.setdefault("body", "")
        parsed.setdefault("metadata", {})
        parsed["uri"] = uri
        return parsed

    def _list_nodes_in_namespace(self, namespace_uri: str) -> List[Dict[str, Any]]:
        client = self._get_client()
        try:
            entries = client.ls(namespace_uri)
        except Exception:
            return []

        nodes: List[Dict[str, Any]] = []
        for entry in entries:
            uri = self._entry_uri(entry)
            if not uri:
                continue
            if uri.endswith("/.abstract.md") or uri.endswith("/.overview.md"):
                continue
            if uri.rsplit("/", 1)[-1].startswith("."):
                continue
            nodes.append(self._read_node(uri))
        return nodes

    @staticmethod
    def _extract_relation_target(rel: Dict[str, Any]) -> str:
        return (
            rel.get("to_uri")
            or rel.get("target_uri")
            or rel.get("uri")
            or rel.get("to")
            or rel.get("target")
            or ""
        )

    def _read_edges_for_node(self, from_uri: str) -> List[Dict[str, Any]]:
        client = self._get_client()
        try:
            relations = client.relations(from_uri) or []
        except Exception:
            return []

        edges: List[Dict[str, Any]] = []
        for rel in relations:
            if not isinstance(rel, dict):
                continue
            to_uri = self._extract_relation_target(rel)
            if not to_uri:
                continue
            edge_type, reason = self._parse_relation_reason(rel.get("reason", ""))
            edges.append(
                {
                    "id": f"{from_uri}->{to_uri}:{edge_type}",
                    "from_uri": from_uri,
                    "to_uri": to_uri,
                    "type": edge_type,
                    "reason": reason,
                }
            )
        return edges

    def get_knowledge_map(self, project_id: str) -> Dict[str, Any]:
        self.ensure_project_namespace(project_id)

        nodes: List[Dict[str, Any]] = []
        for namespace in sorted(set(NODE_TYPE_TO_NAMESPACE.values())):
            uri = self.namespace_uri(project_id, namespace)
            nodes.extend(self._list_nodes_in_namespace(uri))

        dedup_nodes: Dict[str, Dict[str, Any]] = {}
        for node in nodes:
            uri = node.get("uri")
            if uri:
                dedup_nodes[uri] = node
        nodes = list(dedup_nodes.values())

        edge_map: Dict[str, Dict[str, Any]] = {}
        for node in nodes:
            from_uri = node.get("uri", "")
            if not from_uri:
                continue
            for edge in self._read_edges_for_node(from_uri):
                key = edge["id"]
                edge_map[key] = edge

        edges = list(edge_map.values())
        timeline = [n for n in nodes if n.get("type") == "event"]
        timeline.sort(key=lambda n: (n.get("metadata", {}).get("order_index", 10**9), n.get("title", "")))

        return {
            "project_id": project_id,
            "root_uri": self.project_root_uri(project_id),
            "nodes": nodes,
            "edges": edges,
            "timeline": timeline,
            "stats": {
                "node_count": len(nodes),
                "edge_count": len(edges),
            },
            "generated_at": self._now_iso(),
        }

    def _resolve_node_uri(self, project_id: str, ref: Any) -> str:
        if isinstance(ref, str):
            if ref.startswith("viking://"):
                return ref
            return ref
        if not isinstance(ref, dict):
            return ""
        if ref.get("uri"):
            return ref["uri"]
        node_type = ref.get("type") or ref.get("node_type")
        node_id = ref.get("id") or ref.get("node_id")
        if node_type and node_id:
            return self._node_uri(project_id, node_type, node_id)
        return ""

    def apply_changes(self, project_id: str, changes: Dict[str, Any]) -> Dict[str, Any]:
        upsert_nodes = changes.get("upsert_nodes", []) or []
        for node in upsert_nodes:
            if not isinstance(node, dict):
                continue
            node_type = node.get("type", "fact")
            node_id = str(node.get("id") or node.get("node_id") or "")
            if not node_id:
                continue
            self.upsert_node(
                project_id=project_id,
                node_type=node_type,
                node_id=node_id,
                title=node.get("title", ""),
                body=node.get("body", ""),
                metadata=node.get("metadata", {}),
            )

        delete_nodes = changes.get("delete_node_ids", []) or []
        for ref in delete_nodes:
            uri = self._resolve_node_uri(project_id, ref)
            if uri:
                self.delete_node(uri)

        upsert_edges = changes.get("upsert_edges", []) or []
        for edge in upsert_edges:
            if not isinstance(edge, dict):
                continue
            from_uri = self._resolve_node_uri(project_id, edge.get("from_uri") or edge.get("from"))
            to_single = self._resolve_node_uri(project_id, edge.get("to_uri") or edge.get("to"))
            to_many = [
                self._resolve_node_uri(project_id, item)
                for item in (edge.get("to_uris") or [])
            ]
            to_uris = [u for u in ([to_single] + to_many) if u]
            if from_uri and to_uris:
                self.link_nodes(
                    from_uri=from_uri,
                    to_uris=to_uris,
                    edge_type=edge.get("type", "related_to"),
                    reason=edge.get("reason", ""),
                )

        delete_edges = changes.get("delete_edge_ids", []) or changes.get("delete_edges", []) or []
        for edge in delete_edges:
            if not isinstance(edge, dict):
                continue
            from_uri = self._resolve_node_uri(project_id, edge.get("from_uri") or edge.get("from"))
            to_uri = self._resolve_node_uri(project_id, edge.get("to_uri") or edge.get("to"))
            if from_uri and to_uri:
                self.unlink_nodes(from_uri, [to_uri])

        return self.get_knowledge_map(project_id)

    @staticmethod
    def _normalize_review_payload(review_payload: Any) -> Dict[str, Any]:
        if isinstance(review_payload, dict):
            return review_payload
        if isinstance(review_payload, str):
            try:
                parsed = json.loads(review_payload)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                return {"summary": review_payload}
        return {"summary": str(review_payload)}

    @staticmethod
    def _extract_claims(review: Dict[str, Any]) -> List[Dict[str, Any]]:
        claims = review.get("extracted_claims")
        if isinstance(claims, list):
            return [c for c in claims if isinstance(c, dict)]

        fallback = review.get("claims")
        if isinstance(fallback, list):
            return [c for c in fallback if isinstance(c, dict)]

        return []

    @staticmethod
    def _fact_id_from_claim(claim: Dict[str, Any], idx: int) -> str:
        explicit_id = claim.get("id")
        if explicit_id:
            return str(explicit_id)
        text = json.dumps(claim, sort_keys=True, ensure_ascii=False)
        digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
        return f"fact-{idx:03d}-{digest}"

    def confirm_review_writeback(
        self,
        project_id: str,
        chapter_id: str,
        review_payload: Any,
        review_id: str = "",
    ) -> Dict[str, Any]:
        review = self._normalize_review_payload(review_payload)
        claims = self._extract_claims(review)

        rid = review_id.strip() or f"review-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        review_node = self.upsert_review(
            project_id=project_id,
            review_id=rid,
            payload={
                **review,
                "chapter_id": chapter_id,
                "confirmed_at": self._now_iso(),
            },
        )

        chapter_uri = self._node_uri(project_id, "chapter", chapter_id)
        fact_uris: List[str] = []
        created_links = 0

        for idx, claim in enumerate(claims, start=1):
            fact_id = self._fact_id_from_claim(claim, idx)
            fact_node = self.upsert_fact(
                project_id=project_id,
                fact_id=fact_id,
                payload={
                    **claim,
                    "chapter_id": chapter_id,
                    "review_id": rid,
                    "claim_index": idx,
                },
            )
            fact_uris.append(fact_node["uri"])

            self.link_nodes(
                from_uri=fact_node["uri"],
                to_uris=[review_node["uri"]],
                edge_type="derived_from_review",
            )
            created_links += 1

            try:
                self._get_client().stat(chapter_uri)
                self.link_nodes(
                    from_uri=fact_node["uri"],
                    to_uris=[chapter_uri],
                    edge_type="belongs_to_chapter",
                )
                created_links += 1
            except Exception:
                pass

        return {
            "project_id": project_id,
            "chapter_id": chapter_id,
            "review_uri": review_node["uri"],
            "review_id": rid,
            "fact_uris": fact_uris,
            "fact_count": len(fact_uris),
            "created_links": created_links,
            "confirmed_at": self._now_iso(),
        }
