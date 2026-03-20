"""
Thin compatibility layer around the OpenViking-backed knowledge service.

Routers use this module so they can safely operate even when the knowledge
service is unavailable or still being initialized.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Dict

from ..config import get_config
from .knowledge_graph_service import KnowledgeGraphService


_SERVICE_LOCK = threading.Lock()
_SHARED_SERVICE: KnowledgeGraphService | None = None
_SHARED_SERVICE_KEY: tuple[str, str] | None = None
logger = logging.getLogger(__name__)


def _get_or_create_service():
    global _SHARED_SERVICE, _SHARED_SERVICE_KEY
    cfg = get_config()
    key = (cfg.ov_config_path, cfg.ov_data_path)

    # Fast path: avoid lock contention for normal request calls.
    if _SHARED_SERVICE is not None and _SHARED_SERVICE_KEY == key:
        return _SHARED_SERVICE

    # Slow path: serialize creation/replacement only.
    with _SERVICE_LOCK:
        if _SHARED_SERVICE is not None and _SHARED_SERVICE_KEY == key:
            return _SHARED_SERVICE

        if _SHARED_SERVICE is not None:
            try:
                _SHARED_SERVICE.close()
            except Exception:
                pass

        try:
            _SHARED_SERVICE = KnowledgeGraphService(cfg.ov_config_path, cfg.ov_data_path)
        except TypeError:
            _SHARED_SERVICE = KnowledgeGraphService()
        _SHARED_SERVICE_KEY = key
        return _SHARED_SERVICE


def reset_shared_service():
    global _SHARED_SERVICE, _SHARED_SERVICE_KEY
    with _SERVICE_LOCK:
        if _SHARED_SERVICE is not None:
            try:
                _SHARED_SERVICE.close()
            except Exception:
                pass
        _SHARED_SERVICE = None
        _SHARED_SERVICE_KEY = None


def _call(method_name: str, *args, **kwargs) -> Dict[str, Any]:
    try:
        service = _get_or_create_service()
        method = getattr(service, method_name, None)
        if method is None:
            return {}
        result = method(*args, **kwargs)
        return result if isinstance(result, dict) else {"result": result}
    except Exception:
        logger.exception("OpenViking knowledge sync failed during %s", method_name)
        return {}


def ensure_project_namespace(project_id: str) -> Dict[str, Any]:
    return _call("ensure_project_namespace", project_id)


def sync_character(project_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    return _call("sync_character", project_id, payload)


def sync_timeline_event(project_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    return _call("sync_timeline_event", project_id, payload)


def sync_world(project_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    return _call("sync_world", project_id, payload)


def sync_chapter(project_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    return _call("sync_chapter", project_id, payload)


def get_knowledge_map(project_id: str) -> Dict[str, Any]:
    return _call("get_knowledge_map", project_id)


def apply_knowledge_changes(project_id: str, change_set: Dict[str, Any]) -> Dict[str, Any]:
    return _call("apply_changes", project_id, change_set)


def confirm_review_writeback(project_id: str, chapter_id: str, review_payload: Dict[str, Any]) -> Dict[str, Any]:
    return _call("confirm_review_writeback", project_id, chapter_id, review_payload)
