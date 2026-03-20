"""
ComfyUI Service - Image generation integration (reserved).

Configuration is read from ov.conf comfyui section:
{
    "comfyui": {
        "api_base": "http://127.0.0.1:8188",
        "enabled": false,
        "default_workflow": "default"
    }
}
"""

from typing import Any, Dict, List, Optional

from ..config import get_config


class ComfyUIService:
    """ComfyUI API client for image generation."""

    def __init__(self):
        cfg = get_config()
        self.api_base = cfg.comfyui.api_base
        self.enabled = cfg.comfyui.enabled
        self.default_workflow = cfg.comfyui.default_workflow

    async def generate_image(
        self,
        prompt: str,
        workflow_template: str = "default",
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Generate image via ComfyUI API. To be implemented in Phase 5."""
        raise NotImplementedError("ComfyUI integration pending. Configure comfyui section in ov.conf.")

    async def get_workflows(self) -> List[Dict[str, Any]]:
        """List available ComfyUI workflows."""
        raise NotImplementedError("ComfyUI integration pending.")

    async def check_status(self, task_id: str) -> Dict[str, Any]:
        """Check image generation task status."""
        raise NotImplementedError("ComfyUI integration pending.")
