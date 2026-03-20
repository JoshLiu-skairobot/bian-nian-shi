import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from literary_editor.backend.app import database
from literary_editor.backend.app.config import init_config
from literary_editor.backend.app.routers import timeline, world
from literary_editor.backend.app.routers.world import WorldData
from literary_editor.backend.app.schemas.timeline import TimelineEventCreate


class TimelineAndWorldSyncTests(unittest.TestCase):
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

    def test_create_timeline_event_returns_quickly_for_chinese_input_when_sync_is_slow(self):
        payload = TimelineEventCreate(
            label="\u6d4b\u8bd5\u4e8b\u4ef6\u4e00",
            description="\u4e2d\u6587\u65f6\u95f4\u7ebf\u63cf\u8ff0",
            character_ids='["\u89d2\u8272A"]',
            chapter_id="chapter-1",
        )

        with patch.object(timeline, "sync_timeline_event", side_effect=self._slow_sync):
            with self.assertLogs("literary_editor.backend.app.routers.timeline", level="WARNING") as logs:
                started = time.perf_counter()
                response = timeline.create_event(self.project_id, payload)
                elapsed = time.perf_counter() - started

        self.assertLess(elapsed, 0.1, "timeline creation should not block on slow knowledge sync")
        self.assertEqual(response.label, "\u6d4b\u8bd5\u4e8b\u4ef6\u4e00")
        self.assertEqual(response.description, "\u4e2d\u6587\u65f6\u95f4\u7ebf\u63cf\u8ff0")
        self.assertIn("timed out", "\n".join(logs.output).lower())

    def test_create_timeline_event_returns_quickly_for_english_input_when_sync_is_slow(self):
        payload = TimelineEventCreate(
            label="English Event One",
            description="English timeline description",
            character_ids='["HeroA"]',
            chapter_id="chapter-2",
        )

        with patch.object(timeline, "sync_timeline_event", side_effect=self._slow_sync):
            with self.assertLogs("literary_editor.backend.app.routers.timeline", level="WARNING") as logs:
                started = time.perf_counter()
                response = timeline.create_event(self.project_id, payload)
                elapsed = time.perf_counter() - started

        self.assertLess(elapsed, 0.1, "timeline creation should not block on slow knowledge sync")
        self.assertEqual(response.label, "English Event One")
        self.assertEqual(response.description, "English timeline description")
        self.assertIn("timed out", "\n".join(logs.output).lower())

    def test_update_world_returns_quickly_for_chinese_input_when_sync_is_slow(self):
        payload = WorldData(
            geography="\u5317\u5883\u51b0\u539f",
            magic_system="\u7b26\u6587\u9b54\u6cd5",
            politics="\u4e94\u57ce\u540c\u76df",
            technology="\u84b8\u6c7d\u673a\u68b0",
            customs="\u51ac\u8a93",
            history="\u53e4\u5e1d\u56fd\u5d29\u6e83",
            other="\u4e2d\u6587\u4e16\u754c\u89c2",
        )

        with patch.object(world, "sync_world", side_effect=self._slow_sync):
            with self.assertLogs("literary_editor.backend.app.routers.world", level="WARNING") as logs:
                started = time.perf_counter()
                response = world.update_world(self.project_id, payload)
                elapsed = time.perf_counter() - started

        self.assertLess(elapsed, 0.1, "world saving should not block on slow knowledge sync")
        self.assertEqual(response.geography, "\u5317\u5883\u51b0\u539f")
        self.assertEqual(response.other, "\u4e2d\u6587\u4e16\u754c\u89c2")
        self.assertIn("timed out", "\n".join(logs.output).lower())

    def test_update_world_returns_quickly_for_english_input_when_sync_is_slow(self):
        payload = WorldData(
            geography="Frozen North",
            magic_system="Rune magic",
            politics="Five city alliance",
            technology="Steam engines",
            customs="Winter oath",
            history="Ancient empire fell",
            other="English world payload",
        )

        with patch.object(world, "sync_world", side_effect=self._slow_sync):
            with self.assertLogs("literary_editor.backend.app.routers.world", level="WARNING") as logs:
                started = time.perf_counter()
                response = world.update_world(self.project_id, payload)
                elapsed = time.perf_counter() - started

        self.assertLess(elapsed, 0.1, "world saving should not block on slow knowledge sync")
        self.assertEqual(response.geography, "Frozen North")
        self.assertEqual(response.other, "English world payload")
        self.assertIn("timed out", "\n".join(logs.output).lower())


if __name__ == "__main__":
    unittest.main()
