"""
Application configuration - reads ov.conf and exposes all service endpoints.

All external service endpoints (LLM, ComfyUI, Embedding, VLM) are configurable
through ov.conf so they can be easily modified.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class LLMConfig:
    api_base: str = ""
    api_key: str = ""
    model: str = ""
    provider: str = "openai"
    max_concurrent: int = 1


@dataclass
class EmbeddingConfig:
    api_base: str = ""
    api_key: str = ""
    provider: str = "jina"
    model: str = ""
    dimension: int = 1024
    batch_size: int = 1
    max_concurrent: int = 1


@dataclass
class ComfyUIConfig:
    api_base: str = "http://127.0.0.1:8188"
    enabled: bool = False
    default_workflow: str = "default"


@dataclass
class StorageConfig:
    workspace: str = "./data"
    vectordb_backend: str = "local"


@dataclass
class ServerConfig:
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: list = field(default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"])


@dataclass
class AppConfig:
    llm: LLMConfig = field(default_factory=LLMConfig)
    vlm: LLMConfig = field(default_factory=LLMConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    comfyui: ComfyUIConfig = field(default_factory=ComfyUIConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    db_path: str = ""
    ov_config_path: str = ""
    ov_data_path: str = ""

    @classmethod
    def from_ov_conf(cls, config_path: str, project_root: Optional[str] = None) -> "AppConfig":
        """Load configuration from ov.conf file."""
        config_path = os.path.abspath(config_path)
        if project_root is None:
            project_root = str(Path(config_path).parent)

        with open(config_path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        cfg = cls()
        cfg.ov_config_path = config_path
        cfg.ov_data_path = os.path.join(project_root, raw.get("storage", {}).get("workspace", "./data"))
        cfg.db_path = os.path.join(project_root, "literary_editor", "backend", "data", "literary_editor.db")

        # VLM / LLM config (same section in ov.conf)
        vlm = raw.get("vlm", {})
        cfg.llm = LLMConfig(
            api_base=vlm.get("api_base", ""),
            api_key=vlm.get("api_key", ""),
            model=vlm.get("model", ""),
            provider=vlm.get("provider", "openai"),
            max_concurrent=vlm.get("max_concurrent", 1),
        )
        cfg.vlm = cfg.llm  # same endpoint for now

        # Embedding config
        emb = raw.get("embedding", {})
        dense = emb.get("dense", {})
        cfg.embedding = EmbeddingConfig(
            api_base=dense.get("api_base", ""),
            api_key=dense.get("api_key", ""),
            provider=dense.get("provider", "jina"),
            model=dense.get("model", ""),
            dimension=dense.get("dimension", 1024),
            batch_size=dense.get("batch_size", 1),
            max_concurrent=emb.get("max_concurrent", 1),
        )

        # ComfyUI config (new section, optional in ov.conf)
        comfy = raw.get("comfyui", {})
        cfg.comfyui = ComfyUIConfig(
            api_base=comfy.get("api_base", "http://127.0.0.1:8188"),
            enabled=comfy.get("enabled", False),
            default_workflow=comfy.get("default_workflow", "default"),
        )

        # Storage
        storage = raw.get("storage", {})
        cfg.storage = StorageConfig(
            workspace=storage.get("workspace", "./data"),
            vectordb_backend=storage.get("vectordb", {}).get("backend", "local"),
        )

        # Server
        server = raw.get("server", {})
        cfg.server = ServerConfig(
            host=server.get("host", "127.0.0.1"),
            port=server.get("literary_editor_port", 8000),
        )

        return cfg


# Global config instance - initialized in main.py
_config: Optional[AppConfig] = None


def get_config() -> AppConfig:
    global _config
    if _config is None:
        # Default: look for ov.conf in project root
        project_root = str(Path(__file__).parent.parent.parent.parent)
        config_path = os.path.join(project_root, "ov.conf")
        _config = AppConfig.from_ov_conf(config_path, project_root)
    return _config


def init_config(config_path: str, project_root: Optional[str] = None) -> AppConfig:
    global _config
    _config = AppConfig.from_ov_conf(config_path, project_root)
    return _config
