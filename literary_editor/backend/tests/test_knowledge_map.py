import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from literary_editor.backend.app import database
from literary_editor.backend.app.config import init_config
from literary_editor.backend.app.routers import knowledge_map


class KnowledgeMapTests(unittest.TestCase):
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
                        "model": "GPT-5.4",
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

    @patch("literary_editor.backend.app.routers.knowledge_map.get_knowledge_map")
    def test_get_snapshot_normalizes_unknown_nodes(self, mock_get):
        mock_get.return_value = {
            "nodes": [
                {"id": "char-1", "type": "unknown", "uri": f"viking://resources/novels/{self.project_id}/characters/char-1"},
                {"id": "fact-1", "type": "fact", "uri": f"viking://resources/novels/{self.project_id}/facts/fact-1"},
            ],
            "edges": [],
            "timeline": [],
            "stats": {"node_count": 2, "edge_count": 0},
        }
        response = knowledge_map.read_knowledge_map(self.project_id)
        types = {node.id: node.type for node in response.nodes}
        self.assertEqual(types["char-1"], "character")
        self.assertEqual(types["fact-1"], "chapter_fact")

    @patch("literary_editor.backend.app.routers.knowledge_map.apply_knowledge_changes")
    @patch("literary_editor.backend.app.routers.knowledge_map.get_knowledge_map")
    def test_update_edges_round_trip_keeps_node_ids(self, mock_get, mock_apply):
        mock_get.return_value = {
            "nodes": [
                {"id": "alpha", "type": "character", "uri": "viking://.../characters/alpha"},
                {"id": "beta", "type": "event", "uri": "viking://.../events/beta"},
            ],
            "edges": [],
            "timeline": [],
            "stats": {"node_count": 2, "edge_count": 0},
        }
        mock_apply.return_value = {
            "nodes": [],
            "edges": [
                {
                    "id": "edge-1",
                    "from_uri": "viking://.../characters/alpha",
                    "to_uri": "viking://.../events/beta",
                    "type": "related_to",
                }
            ],
            "timeline": [],
        }
        response = knowledge_map.update_knowledge_map(self.project_id, knowledge_map.KnowledgeMapChangeSet())
        edge = response.snapshot.edges[0]
        self.assertEqual(edge.source, "alpha")
        self.assertEqual(edge.target, "beta")

    @patch("literary_editor.backend.app.routers.knowledge_map.get_knowledge_map", side_effect=RuntimeError("ov unavailable"))
    def test_get_fallbacks_when_knowledge_sync_fails(self, mock_get):
        with self.assertLogs("literary_editor.backend.app.routers.knowledge_map", level="WARNING") as logs:
            response = knowledge_map.read_knowledge_map(self.project_id)
        self.assertEqual(response.nodes, [])
        self.assertIn("falling back", "\n".join(logs.output).lower())

    @patch("literary_editor.backend.app.routers.knowledge_map.apply_knowledge_changes")
    @patch("literary_editor.backend.app.routers.knowledge_map.get_knowledge_map")
    def test_update_returns_fallback_quickly_when_apply_is_slow(self, mock_get, mock_apply):
        mock_get.return_value = {
            "nodes": [
                {"id": "alpha", "type": "character", "uri": "viking://.../characters/alpha"},
                {"id": "beta", "type": "event", "uri": "viking://.../events/beta"},
            ],
            "edges": [],
            "timeline": [],
            "stats": {"node_count": 2, "edge_count": 0},
        }

        def slow_apply(*_args, **_kwargs):
            time.sleep(0.2)
            return {"nodes": [], "edges": [], "timeline": []}

        mock_apply.side_effect = slow_apply

        with self.assertLogs("literary_editor.backend.app.routers.knowledge_map", level="WARNING") as logs:
            started = time.perf_counter()
            response = knowledge_map.update_knowledge_map(
                self.project_id,
                knowledge_map.KnowledgeMapChangeSet(
                    upsert_edges=[
                        knowledge_map.KnowledgeEdge(
                            id="edge-1",
                            source="alpha",
                            target="beta",
                            type="related_to",
                            label="related_to",
                        )
                    ]
                ),
            )
            elapsed = time.perf_counter() - started

        self.assertLess(elapsed, 0.1, "knowledge-map updates should not block on slow OpenViking writes")
        self.assertTrue(response.ok)
        self.assertIn("timed out", "\n".join(logs.output).lower())

    @patch("literary_editor.backend.app.routers.knowledge_map.apply_knowledge_changes")
    @patch("literary_editor.backend.app.routers.knowledge_map.get_knowledge_map")
    def test_update_returns_fallback_quickly_when_initial_snapshot_is_slow(self, mock_get, mock_apply):
        def slow_snapshot(*_args, **_kwargs):
            time.sleep(0.3)
            return {
                "nodes": [
                    {"id": "alpha", "type": "character", "uri": "viking://.../characters/alpha"},
                    {"id": "beta", "type": "event", "uri": "viking://.../events/beta"},
                ],
                "edges": [],
                "timeline": [],
                "stats": {"node_count": 2, "edge_count": 0},
            }

        mock_get.side_effect = slow_snapshot
        mock_apply.return_value = {"nodes": [], "edges": [], "timeline": []}

        with self.assertLogs("literary_editor.backend.app.routers.knowledge_map", level="WARNING") as logs:
            started = time.perf_counter()
            response = knowledge_map.update_knowledge_map(
                self.project_id,
                knowledge_map.KnowledgeMapChangeSet(
                    upsert_edges=[
                        knowledge_map.KnowledgeEdge(
                            id="edge-1",
                            source="alpha",
                            target="beta",
                            type="related_to",
                            label="related_to",
                        )
                    ]
                ),
            )
            elapsed = time.perf_counter() - started

        self.assertLess(
            elapsed,
            0.1,
            "knowledge-map updates should not block on a slow initial snapshot read",
        )
        self.assertTrue(response.ok)
        self.assertIn("timed out", "\n".join(logs.output).lower())

    @patch("literary_editor.backend.app.routers.knowledge_map.apply_knowledge_changes")
    @patch("literary_editor.backend.app.routers.knowledge_map.get_knowledge_map")
    def test_update_projects_edges_into_sqlite_fallback_when_knowledge_service_is_slow(
        self,
        mock_get,
        mock_apply,
    ):
        with database.get_db() as conn:
            conn.execute(
                """
                INSERT INTO characters (id, project_id, name, ov_uri, relationships, created_at, updated_at)
                VALUES (?, ?, ?, ?, '[]', '2026-03-19T00:00:00', '2026-03-19T00:00:00')
                """,
                (
                    "alpha",
                    self.project_id,
                    "Alpha",
                    "viking://.../characters/alpha",
                ),
            )
            conn.execute(
                """
                INSERT INTO characters (id, project_id, name, ov_uri, relationships, created_at, updated_at)
                VALUES (?, ?, ?, ?, '[]', '2026-03-19T00:00:00', '2026-03-19T00:00:00')
                """,
                (
                    "beta",
                    self.project_id,
                    "Beta",
                    "viking://.../characters/beta",
                ),
            )

        mock_get.return_value = {
            "nodes": [
                {"id": "alpha", "type": "character", "uri": "viking://.../characters/alpha"},
                {"id": "beta", "type": "character", "uri": "viking://.../characters/beta"},
            ],
            "edges": [],
            "timeline": [],
            "stats": {"node_count": 2, "edge_count": 0},
        }

        def slow_apply(*_args, **_kwargs):
            time.sleep(0.2)
            return {"nodes": [], "edges": [], "timeline": []}

        mock_apply.side_effect = slow_apply

        response = knowledge_map.update_knowledge_map(
            self.project_id,
            knowledge_map.KnowledgeMapChangeSet(
                upsert_edges=[
                    knowledge_map.KnowledgeEdge(
                        id="edge-projected",
                        source="alpha",
                        target="beta",
                        type="related_to",
                        label="related_to",
                        reason="projected",
                    )
                ]
            ),
        )

        response_edges = {edge.id for edge in response.snapshot.edges}
        self.assertIn("edge-projected", response_edges)

        with patch(
            "literary_editor.backend.app.routers.knowledge_map.get_knowledge_map",
            side_effect=RuntimeError("ov unavailable"),
        ):
            fallback_snapshot = knowledge_map.read_knowledge_map(self.project_id)

        fallback_edges = {edge.id for edge in fallback_snapshot.edges}
        self.assertIn("edge-projected", fallback_edges)


if __name__ == "__main__":
    unittest.main()
