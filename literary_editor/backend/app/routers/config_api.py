"""Configuration endpoint - exposes current service config (read-only)."""

from fastapi import APIRouter
from pydantic import BaseModel

from ..config import get_config

router = APIRouter(prefix="/api/v1/config", tags=["config"])


class ServiceEndpoints(BaseModel):
    """All configurable service endpoints, exposed to frontend."""
    llm_api_base: str
    llm_model: str
    llm_provider: str
    embedding_api_base: str
    embedding_model: str
    embedding_provider: str
    vlm_api_base: str
    vlm_model: str
    comfyui_api_base: str
    comfyui_enabled: bool


@router.get("", response_model=ServiceEndpoints)
def get_service_config():
    """Return current service endpoints configuration.

    All these values come from ov.conf and can be modified there.
    """
    cfg = get_config()
    return ServiceEndpoints(
        llm_api_base=cfg.llm.api_base,
        llm_model=cfg.llm.model,
        llm_provider=cfg.llm.provider,
        embedding_api_base=cfg.embedding.api_base,
        embedding_model=cfg.embedding.model,
        embedding_provider=cfg.embedding.provider,
        vlm_api_base=cfg.vlm.api_base,
        vlm_model=cfg.vlm.model,
        comfyui_api_base=cfg.comfyui.api_base,
        comfyui_enabled=cfg.comfyui.enabled,
    )
