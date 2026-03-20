import asyncio
import unittest
from unittest.mock import patch

from fastapi import WebSocketDisconnect

from literary_editor.backend.app import main


class FakeChatService:
    def __init__(self):
        self.saved_messages = []

    async def stream_response(self, **_kwargs):
        yield "chunk-one"

    def save_messages(self, *args):
        self.saved_messages.append(args)


class FakeWebSocket:
    def __init__(self, messages):
        self.messages = list(messages)
        self.sent = []
        self.url = "ws://testserver/ws/chat/project-42"

    async def accept(self):
        return None

    async def receive_json(self):
        if self.messages:
            return self.messages.pop(0)
        raise WebSocketDisconnect(code=1001, reason="client closed")

    async def send_json(self, payload):
        self.sent.append(payload)


class DisconnectingWebSocket(FakeWebSocket):
    def __init__(self, messages):
        super().__init__(messages)
        self.send_attempts = 0

    async def send_json(self, payload):
        self.send_attempts += 1
        if self.send_attempts >= 2:
            raise WebSocketDisconnect(code=1006, reason="client went away")
        self.sent.append(payload)


class ChatLoggingTests(unittest.TestCase):
    def test_log_chat_connection_records_project_and_url(self):
        with self.assertLogs("literary_editor.chat", level="INFO") as logs:
            main.log_chat_connection("project-1", "ws://chat")

        record = logs.records[-1]
        self.assertEqual("chat websocket connected", record.message)
        self.assertEqual("project-1", record.project_id)
        self.assertEqual("ws://chat", record.url)

    def test_log_chat_disconnect_records_code_and_reason(self):
        with self.assertLogs("literary_editor.chat", level="INFO") as logs:
            main.log_chat_disconnect("project-2", "ws://chat", 1006, "abrupt")

        record = logs.records[-1]
        self.assertEqual("chat websocket disconnected", record.message)
        self.assertEqual(1006, record.close_code)
        self.assertEqual("abrupt", record.close_reason)

    def test_log_chat_first_message_is_marked(self):
        with self.assertLogs("literary_editor.chat", level="INFO") as logs:
            main.log_chat_first_message("project-3", "ws://chat")

        record = logs.records[-1]
        self.assertEqual("chat websocket received first message", record.message)
        self.assertEqual("project-3", record.project_id)
        self.assertEqual("ws://chat", record.url)

    def test_log_chat_stream_started_is_marked(self):
        with self.assertLogs("literary_editor.chat", level="INFO") as logs:
            main.log_chat_stream_started("project-4", "ws://chat")

        record = logs.records[-1]
        self.assertEqual("chat websocket stream started", record.message)
        self.assertEqual("project-4", record.project_id)
        self.assertEqual("ws://chat", record.url)

    def test_websocket_chat_logs_connection_message_stream_and_disconnect(self):
        fake_service = FakeChatService()
        fake_socket = FakeWebSocket(
            [
                {
                    "chapter_id": "chapter-abc",
                    "content": "Write the next paragraph.",
                    "current_chapter_text": "Current chapter text.",
                }
            ]
        )

        with patch.object(main, "chat_service", fake_service):
            with self.assertLogs("literary_editor.chat", level="INFO") as logs:
                asyncio.run(main.websocket_chat(fake_socket, "project-42"))

        output = "\n".join(logs.output)
        self.assertIn("chat websocket connected", output)
        self.assertIn("chat websocket received first message", output)
        self.assertIn("chat websocket stream started", output)
        self.assertIn("chat websocket disconnected", output)
        self.assertEqual(fake_socket.sent[0]["type"], "stream_start")
        self.assertEqual(fake_socket.sent[1]["type"], "stream_chunk")
        self.assertEqual(fake_socket.sent[2]["type"], "stream_end")
        self.assertEqual(len(fake_service.saved_messages), 1)
        self.assertEqual(fake_service.saved_messages[0][1], "chapter-abc")

    def test_websocket_chat_persists_partial_response_when_client_disconnects_mid_stream(self):
        fake_service = FakeChatService()
        fake_socket = DisconnectingWebSocket(
            [
                {
                    "chapter_id": "chapter-xyz",
                    "content": "Write the next paragraph.",
                    "current_chapter_text": "Current chapter text.",
                }
            ]
        )

        with patch.object(main, "chat_service", fake_service):
            with self.assertLogs("literary_editor.chat", level="INFO") as logs:
                asyncio.run(main.websocket_chat(fake_socket, "project-42"))

        output = "\n".join(logs.output)
        self.assertIn("chat websocket disconnected", output)
        self.assertEqual(len(fake_service.saved_messages), 1)
        saved_call = fake_service.saved_messages[0]
        self.assertEqual(saved_call[1], "chapter-xyz")
        self.assertEqual(saved_call[2], "Write the next paragraph.")
        self.assertEqual(saved_call[3], "chunk-one")


if __name__ == "__main__":
    unittest.main()
