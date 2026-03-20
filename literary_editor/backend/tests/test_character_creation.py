import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from literary_editor.backend.app import database
from literary_editor.backend.app.config import init_config
from literary_editor.backend.app.routers import characters
from literary_editor.backend.app.schemas.character import CharacterCreate


class CharacterCreationTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmpdir.cleanup)
        self.project_root = Path(self.tmpdir.name)
        self.config_path = self.project_root / "ov.conf"
        self.config_path.write_text(
            json.dumps(
                {
                    "vlm": {
                        "api_base": "http://127.0.0.1:8001",
                        "api_key": "test-key",
                        "model": "test-model",
                    },
                    "embedding": {
                        "dense": {
                            "api_base": "http://127.0.0.1:8002",
                            "api_key": "embed-key",
                            "model": "embed-model",
                        }
                    },
                    "storage": {"workspace": "./data"},
                }
            ),
            encoding="utf-8",
        )

        init_config(str(self.config_path), str(self.project_root))
        database._DB_INITIALIZED = False
        database.init_db()

        self.project_id = "project-under-test"
        with database.get_db() as conn:
            conn.execute(
                """
                INSERT INTO projects (id, title, genre, synopsis, viking_uri, created_at, updated_at)
                VALUES (?, ?, '', '', ?, '2026-03-19T00:00:00', '2026-03-19T00:00:00')
                """,
                (
                    self.project_id,
                    "Test Project",
                    f"viking://resources/novels/{self.project_id}",
                ),
            )

    def _slow_sync(self, *_args, **_kwargs):
        time.sleep(0.2)
        return {"ov_uri": "viking://resources/slow-sync"}

    def test_create_character_returns_quickly_for_chinese_input_when_sync_is_slow(self):
        payload = CharacterCreate(
            name="测试角色Alpha",
            aliases='["阿尔法"]',
            description="中文描述",
            personality="冷静",
            background="来自北境",
            relationships="[]",
            portrait_url="",
        )

        with patch.object(characters, "sync_character", side_effect=self._slow_sync):
            started = time.perf_counter()
            response = characters.create_character(self.project_id, payload)
            elapsed = time.perf_counter() - started

        self.assertLess(
            elapsed,
            0.1,
            "character creation should not block the request on slow knowledge sync",
        )
        self.assertEqual(response.name, "测试角色Alpha")
        self.assertEqual(response.description, "中文描述")

    def test_create_character_logs_timeout_and_returns_english_payload_when_sync_is_slow(self):
        payload = CharacterCreate(
            name="English Hero Beta",
            aliases='["Beta"]',
            description="English description",
            personality="calm",
            background="from the north",
            relationships="[]",
            portrait_url="",
        )

        with patch.object(characters, "sync_character", side_effect=self._slow_sync):
            with self.assertLogs("literary_editor.backend.app.routers.characters", level="WARNING") as logs:
                started = time.perf_counter()
                response = characters.create_character(self.project_id, payload)
                elapsed = time.perf_counter() - started

        self.assertLess(
            elapsed,
            0.1,
            "character creation should return even when OpenViking sync is slow",
        )
        self.assertEqual(response.name, "English Hero Beta")
        self.assertIn("timed out", "\n".join(logs.output).lower())


if __name__ == "__main__":
    unittest.main()
