import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import mock_open, patch

import mcp_server
from common.recipe import Recipe
from literary_editor.backend.app.config import AppConfig, get_config, init_config
from literary_editor.backend.app.services import knowledge_sync
from literary_editor.backend.app.services.memory_service import MemoryService


class _ExplodingLock:
    def __enter__(self):
        raise AssertionError("lock should not be acquired for cached service lookup")

    def __exit__(self, exc_type, exc, tb):
        return False


class _FakeSharedService:
    def get_knowledge_map(self, project_id):
        return {"project_id": project_id, "nodes": [], "edges": [], "timeline": []}

    def close(self):
        return None


class OpenVikingUtf8AndLockingTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmpdir.cleanup)
        self.project_root = Path(self.tmpdir.name)
        self.config_path = self.project_root / "ov.conf"
        self.config_path.write_text(
            json.dumps(
                {
                    "vlm": {
                        "api_base": "http://127.0.0.1:1234",
                        "api_key": "test-key",
                        "model": "中文模型",
                    },
                    "embedding": {
                        "dense": {
                            "api_base": "http://127.0.0.1:5678",
                            "api_key": "embed-key",
                            "model": "嵌入模型",
                        }
                    },
                    "storage": {"workspace": "./data"},
                }
            ),
            encoding="utf-8",
        )
        init_config(str(self.config_path), str(self.project_root))
        knowledge_sync.reset_shared_service()

    def tearDown(self):
        knowledge_sync.reset_shared_service()

    def test_app_config_reads_config_as_utf8(self):
        handle = mock_open(
            read_data='{"storage": {"workspace": "./data"}, "vlm": {}, "embedding": {}}'
        )
        with patch("builtins.open", handle):
            AppConfig.from_ov_conf(str(self.config_path), str(self.project_root))
        self.assertEqual(handle.call_args.kwargs.get("encoding"), "utf-8")

    def test_recipe_reads_config_as_utf8(self):
        handle = mock_open(
            read_data='{"vlm": {"api_base": "x", "api_key": "y", "model": "中文模型"}}'
        )
        with patch("builtins.open", handle):
            with patch("common.recipe.OpenVikingConfig.from_dict", return_value={"ok": True}):
                with patch("common.recipe.ov.SyncOpenViking") as mock_client_cls:
                    mock_client_cls.return_value.initialize.return_value = None
                    Recipe(config_path=str(self.config_path), data_path=str(self.project_root / "data"))
        self.assertEqual(handle.call_args.kwargs.get("encoding"), "utf-8")

    def test_memory_service_search_degrades_when_openviking_unavailable(self):
        service = MemoryService(str(self.config_path), str(self.project_root / "data"))
        with patch.object(service, "_get_client", side_effect=RuntimeError("openviking offline")):
            results = service.search_project("project-1", "测试问题")
        self.assertEqual(results, [])

    def test_knowledge_sync_cached_service_lookup_does_not_use_global_lock(self):
        cfg = get_config()
        knowledge_sync._SHARED_SERVICE = _FakeSharedService()
        knowledge_sync._SHARED_SERVICE_KEY = (cfg.ov_config_path, cfg.ov_data_path)
        with patch.object(knowledge_sync, "_SERVICE_LOCK", _ExplodingLock()):
            result = knowledge_sync.get_knowledge_map("project-1")
        self.assertEqual(result["project_id"], "project-1")

    def test_mcp_config_loader_reads_utf8_and_preserves_chinese_content(self):
        handle = mock_open(
            read_data='{"vlm": {"api_base": "x", "api_key": "y", "model": "中文模型"}}'
        )
        with patch("builtins.open", handle):
            raw = mcp_server._load_config_dict(str(self.config_path))
        self.assertEqual(raw["vlm"]["model"], "中文模型")
        self.assertEqual(handle.call_args.kwargs.get("encoding"), "utf-8")

    def test_memory_service_reads_utf8_config_during_client_init(self):
        service = MemoryService(str(self.config_path), str(self.project_root / "data"))
        handle = mock_open(
            read_data='{"vlm": {"api_base": "x", "api_key": "y", "model": "中文模型"}, "embedding": {"dense": {}}}'
        )

        fake_ov = types.ModuleType("openviking")

        class FakeClient:
            def __init__(self, path, config):
                self.path = path
                self.config = config

            def initialize(self):
                return None

        fake_ov.SyncOpenViking = FakeClient

        fake_config_module = types.ModuleType("openviking_cli.utils.config.open_viking_config")

        class FakeOpenVikingConfig:
            @staticmethod
            def from_dict(raw):
                return raw

        fake_config_module.OpenVikingConfig = FakeOpenVikingConfig

        with patch("builtins.open", handle):
            with patch.dict(
                "sys.modules",
                {
                    "openviking": fake_ov,
                    "openviking_cli.utils.config.open_viking_config": fake_config_module,
                },
            ):
                service._get_client()

        self.assertEqual(handle.call_args.kwargs.get("encoding"), "utf-8")


    def test_mcp_safe_query_returns_fallback_when_openviking_is_unavailable(self):
        with patch.object(mcp_server, "_get_recipe", side_effect=RuntimeError("offline")):
            result = mcp_server._safe_query_recipe(
                question="测试问题",
                top_k=3,
                temperature=0.7,
                max_tokens=128,
                score_threshold=0.2,
                system_prompt="",
            )

        self.assertIn("OpenViking", result["answer"])
        self.assertEqual(result["context"], [])

    def test_mcp_safe_search_returns_empty_results_when_openviking_is_unavailable(self):
        with patch.object(mcp_server, "_get_recipe", side_effect=RuntimeError("offline")):
            results = mcp_server._safe_search_recipe(
                query="测试检索",
                top_k=3,
                score_threshold=0.2,
                target_uri="",
            )

        self.assertEqual(results, [])

    def test_mcp_safe_add_resource_returns_fallback_when_openviking_is_unavailable(self):
        with patch.object(mcp_server, "_load_config_dict", side_effect=RuntimeError("offline")):
            result = mcp_server._safe_add_resource(
                config_path=str(self.config_path),
                data_path=str(self.project_root / "data"),
                resource_path="https://example.com/doc",
            )

        self.assertIn("OpenViking", result)

    def test_knowledge_sync_logs_failures_before_degrading(self):
        class BrokenService:
            def get_knowledge_map(self, _project_id):
                raise RuntimeError("boom")

        with patch.object(knowledge_sync, "_get_or_create_service", return_value=BrokenService()):
            with self.assertLogs("literary_editor.backend.app.services.knowledge_sync", level="ERROR") as logs:
                result = knowledge_sync.get_knowledge_map("project-1")

        self.assertEqual(result, {})
        self.assertIn("boom", "\n".join(logs.output))


if __name__ == "__main__":
    unittest.main()
