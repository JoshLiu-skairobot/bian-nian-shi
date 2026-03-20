import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from literary_editor.backend.app.config import init_config
from literary_editor.backend.app.services import knowledge_sync


class KnowledgeSyncSingletonTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmpdir.cleanup)
        self.project_root = Path(self.tmpdir.name)
        self.config_path = self.project_root / "ov.conf"
        self.config_path.write_text(
            json.dumps(
                {
                    "vlm": {
                        "api_base": "https://www.right.codes/codex/v1",
                        "api_key": "sk-test",
                        "model": "gpt-5.4",
                    },
                    "embedding": {
                        "dense": {
                            "api_base": "https://api.jina.ai/v1",
                            "api_key": "embed-key",
                            "model": "jina-embeddings-v3",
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

    def test_knowledge_sync_reuses_single_service_instance_for_same_config(self):
        with patch("literary_editor.backend.app.services.knowledge_sync.KnowledgeGraphService") as mock_service_cls:
            instance = mock_service_cls.return_value
            instance.ensure_project_namespace.return_value = {"root": "viking://resources/novels/project-1"}
            instance.get_knowledge_map.return_value = {"nodes": [], "edges": [], "timeline": []}

            knowledge_sync.ensure_project_namespace("project-1")
            knowledge_sync.get_knowledge_map("project-1")

        self.assertEqual(mock_service_cls.call_count, 1)

    def test_knowledge_sync_serializes_service_creation_under_concurrency(self):
        constructor_calls = 0
        constructor_lock = threading.Lock()
        start = threading.Event()

        class FakeService:
            def ensure_project_namespace(self, _project_id):
                return {"root": "viking://resources/novels/project-1"}

            def close(self):
                return None

        def build_service(*_args, **_kwargs):
            nonlocal constructor_calls
            start.wait(timeout=1.0)
            with constructor_lock:
                constructor_calls += 1
            time.sleep(0.05)
            return FakeService()

        with patch("literary_editor.backend.app.services.knowledge_sync.KnowledgeGraphService", side_effect=build_service):
            threads = [
                threading.Thread(target=knowledge_sync.ensure_project_namespace, args=("project-1",))
                for _ in range(4)
            ]
            for thread in threads:
                thread.start()
            start.set()
            for thread in threads:
                thread.join(timeout=1.0)

        self.assertEqual(constructor_calls, 1)


if __name__ == "__main__":
    unittest.main()
