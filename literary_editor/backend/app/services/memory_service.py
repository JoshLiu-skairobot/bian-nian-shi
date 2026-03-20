"""
Memory Service - OpenViking integration for novel project memory.

Handles reading/writing character profiles, world-building, timeline,
and chapter facts to OpenViking for semantic search.

Phase 3 will fully implement all memory sync operations.
"""

import threading
from typing import Any, Dict, List, Optional

from .knowledge_graph_service import KnowledgeGraphService


class MemoryService:
    """Manages OpenViking memory for novel projects."""

    def __init__(self, config_path: str, data_path: str):
        self.config_path = config_path
        self.data_path = data_path
        self._client = None
        self._client_lock = threading.Lock()
        self._knowledge_graph: Optional[KnowledgeGraphService] = None

    def _get_client(self):
        """Lazy-initialize OpenViking client."""
        if self._client is not None:
            return self._client

        # Serialize first-time initialization only.
        with self._client_lock:
            if self._client is not None:
                return self._client

            import openviking as ov
            from openviking_cli.utils.config.open_viking_config import OpenVikingConfig
            import json

            with open(self.config_path, "r", encoding="utf-8") as f:
                config_dict = json.load(f)
            config = OpenVikingConfig.from_dict(config_dict)
            self._client = ov.SyncOpenViking(path=self.data_path, config=config)
            self._client.initialize()
        return self._client

    def _get_knowledge_graph(self) -> KnowledgeGraphService:
        if self._knowledge_graph is None:
            self._knowledge_graph = KnowledgeGraphService(
                config_path=self.config_path,
                data_path=self.data_path,
                client_getter=self._get_client,
            )
        return self._knowledge_graph

    def search_project(
        self,
        project_id: str,
        query: str,
        top_k: int = 5,
        score_threshold: float = 0.2,
    ) -> List[Dict[str, Any]]:
        """Semantic search within a project's memory scope."""
        try:
            client = self._get_client()
            target_uri = f"viking://resources/novels/{project_id}/"
            results = client.search(query, target_uri=target_uri, score_threshold=score_threshold)
        except Exception:
            return []

        search_results = []
        for resource in results.resources[:top_k]:
            try:
                content = client.read(resource.uri)
                search_results.append({
                    "uri": resource.uri,
                    "score": resource.score,
                    "content": content,
                })
            except Exception:
                continue

        return search_results

    # ---- Knowledge graph compatibility facade ----
    def ensure_project_namespace(self, project_id: str) -> Dict[str, str]:
        return self._get_knowledge_graph().ensure_project_namespace(project_id)

    def sync_character(self, project_id: str, character_dict: Dict[str, Any]) -> Dict[str, Any]:
        return self._get_knowledge_graph().sync_character(project_id, character_dict)

    def sync_timeline_event(self, project_id: str, event_dict: Dict[str, Any]) -> Dict[str, Any]:
        return self._get_knowledge_graph().sync_timeline_event(project_id, event_dict)

    def sync_world(self, project_id: str, world_dict: Dict[str, Any]) -> Dict[str, Any]:
        return self._get_knowledge_graph().sync_world(project_id, world_dict)

    def sync_chapter(self, project_id: str, chapter_dict: Dict[str, Any]) -> Dict[str, Any]:
        return self._get_knowledge_graph().sync_chapter(project_id, chapter_dict)

    def get_knowledge_map(self, project_id: str) -> Dict[str, Any]:
        return self._get_knowledge_graph().get_knowledge_map(project_id)

    def apply_changes(self, project_id: str, change_set: Dict[str, Any]) -> Dict[str, Any]:
        return self._get_knowledge_graph().apply_changes(project_id, change_set)

    def confirm_review_writeback(
        self,
        project_id: str,
        chapter_id: str,
        review_payload: Any,
    ) -> Dict[str, Any]:
        return self._get_knowledge_graph().confirm_review_writeback(
            project_id=project_id,
            chapter_id=chapter_id,
            review_payload=review_payload,
        )

    def close(self):
        if self._knowledge_graph:
            self._knowledge_graph.close()
            self._knowledge_graph = None
        if self._client:
            self._client.close()
            self._client = None
