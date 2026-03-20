import json
import tempfile
import unittest
import uuid
from pathlib import Path

from literary_editor.backend.app import database
from literary_editor.backend.app.config import init_config
from literary_editor.backend.app.routers.chat import clear_messages, list_messages
from literary_editor.backend.app.services.chat_service import ChatService


class ChatServiceChapterScopeTests(unittest.TestCase):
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
        self.chapter_a = "chapter-a"
        self.chapter_b = "chapter-b"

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
            conn.execute(
                """
                INSERT INTO chapters (id, project_id, title, order_index, ov_uri, content_json, content_text, word_count, status, created_at, updated_at)
                VALUES (?, ?, 'Chapter A', 0, '', '{}', 'A text', 2, 'draft', '2026-03-19T00:00:01', '2026-03-19T00:00:01')
                """,
                (self.chapter_a, self.project_id),
            )
            conn.execute(
                """
                INSERT INTO chapters (id, project_id, title, order_index, ov_uri, content_json, content_text, word_count, status, created_at, updated_at)
                VALUES (?, ?, 'Chapter B', 1, '', '{}', 'B text', 2, 'draft', '2026-03-19T00:00:02', '2026-03-19T00:00:02')
                """,
                (self.chapter_b, self.project_id),
            )
            conn.execute(
                """
                INSERT INTO chat_messages (id, project_id, role, content, context_sources, created_at)
                VALUES (?, ?, 'user', 'A user 1', '[]', '2026-03-19T00:00:10')
                """,
                (str(uuid.uuid4()), self.project_id),
            )
            conn.execute(
                """
                INSERT INTO chat_messages (id, project_id, role, content, context_sources, created_at)
                VALUES (?, ?, 'assistant', 'A assistant 1', '[]', '2026-03-19T00:00:11')
                """,
                (str(uuid.uuid4()), self.project_id),
            )

    def _insert_chapter_messages(self):
        with database.get_db() as conn:
            conn.execute(
                """
                INSERT INTO chat_messages (id, project_id, chapter_id, role, content, context_sources, created_at)
                VALUES (?, ?, ?, 'user', 'A user 2', '[]', '2026-03-19T00:00:12')
                """,
                (str(uuid.uuid4()), self.project_id, self.chapter_a),
            )
            conn.execute(
                """
                INSERT INTO chat_messages (id, project_id, chapter_id, role, content, context_sources, created_at)
                VALUES (?, ?, ?, 'assistant', 'A assistant 2', '[]', '2026-03-19T00:00:13')
                """,
                (str(uuid.uuid4()), self.project_id, self.chapter_a),
            )
            conn.execute(
                """
                INSERT INTO chat_messages (id, project_id, chapter_id, role, content, context_sources, created_at)
                VALUES (?, ?, ?, 'user', 'B user 1', '[]', '2026-03-19T00:00:14')
                """,
                (str(uuid.uuid4()), self.project_id, self.chapter_b),
            )

    def test_load_chat_history_only_returns_messages_for_selected_chapter(self):
        self._insert_chapter_messages()
        service = ChatService()

        history = service._load_chat_history(self.project_id, chapter_id=self.chapter_a, limit=20)

        self.assertEqual(
            history,
            [
                {"role": "user", "content": "A user 2"},
                {"role": "assistant", "content": "A assistant 2"},
            ],
        )

    def test_chat_rest_list_can_filter_messages_by_chapter(self):
        self._insert_chapter_messages()

        rows = list_messages(self.project_id, chapter_id=self.chapter_b, limit=50, offset=0)

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].chapter_id, self.chapter_b)
        self.assertEqual(rows[0].content, "B user 1")

    def test_chat_rest_clear_can_delete_messages_for_one_chapter_only(self):
        self._insert_chapter_messages()

        clear_messages(self.project_id, chapter_id=self.chapter_a)

        with database.get_db() as conn:
            chapter_a_count = conn.execute(
                "SELECT COUNT(*) AS count FROM chat_messages WHERE project_id = ? AND chapter_id = ?",
                (self.project_id, self.chapter_a),
            ).fetchone()["count"]
            chapter_b_count = conn.execute(
                "SELECT COUNT(*) AS count FROM chat_messages WHERE project_id = ? AND chapter_id = ?",
                (self.project_id, self.chapter_b),
            ).fetchone()["count"]

        self.assertEqual(chapter_a_count, 0)
        self.assertEqual(chapter_b_count, 1)


if __name__ == "__main__":
    unittest.main()
