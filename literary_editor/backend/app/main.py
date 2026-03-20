"""
Literary Editor Agent - FastAPI Application Entry Point

启动命令:
    cd E:/openviking
    uv run uvicorn literary_editor.backend.app.main:app --reload --port 8000
"""

import asyncio
import logging
import os
import traceback
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import get_config, init_config
from .database import get_db, init_db
from .routers import (
    chapters,
    characters,
    chat,
    config_api,
    images,
    knowledge_map,
    projects,
    reviews,
    timeline,
    world,
)
from .services.chat_service import ChatService
from .services.editor_agent import EditorAgent


chat_service: Optional[ChatService] = None
review_agent: Optional[EditorAgent] = None
logger = logging.getLogger("literary_editor.chat")


def log_chat_connection(project_id: str, url: str):
    logger.info(
        "chat websocket connected",
        extra={"project_id": project_id, "url": url},
    )


def log_chat_disconnect(project_id: str, url: str, close_code: int, close_reason: str | None):
    logger.info(
        "chat websocket disconnected",
        extra={
            "project_id": project_id,
            "url": url,
            "close_code": close_code,
            "close_reason": close_reason or "",
        },
    )


def log_chat_first_message(project_id: str, url: str):
    logger.info(
        "chat websocket received first message",
        extra={"project_id": project_id, "url": url},
    )


def log_chat_stream_started(project_id: str, url: str):
    logger.info(
        "chat websocket stream started",
        extra={"project_id": project_id, "url": url},
    )


async def _persist_chat_exchange(
    project_id: str,
    chapter_id: str,
    user_content: str,
    assistant_content: str,
    user_msg_id: str,
    assistant_msg_id: str,
):
    await asyncio.to_thread(
        chat_service.save_messages,
        project_id,
        chapter_id,
        user_content,
        assistant_content,
        user_msg_id,
        assistant_msg_id,
    )


async def _send_chat_event(websocket: WebSocket, payload: dict):
    try:
        await websocket.send_json(payload)
    except WebSocketDisconnect:
        raise
    except RuntimeError as exc:
        raise WebSocketDisconnect(code=1006, reason=str(exc)) from exc


@asynccontextmanager
async def lifespan(app: FastAPI):
    global chat_service, review_agent
    project_root = str(Path(__file__).parent.parent.parent.parent)
    config_path = os.path.join(project_root, "ov.conf")
    init_config(config_path, project_root)
    init_db()
    chat_service = ChatService()
    review_agent = EditorAgent()
    print(f"Literary Editor started. DB: {get_config().db_path}")
    print(f"LLM: {get_config().llm.api_base} ({get_config().llm.model})")
    print(f"Embedding: {get_config().embedding.api_base} ({get_config().embedding.model})")
    print(f"ComfyUI: {get_config().comfyui.api_base} (enabled={get_config().comfyui.enabled})")
    yield


app = FastAPI(
    title="Literary Editor Agent",
    description="文学编辑 Agent 交互系统 - AI 辅助小说创作平台",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects.router)
app.include_router(chapters.router)
app.include_router(characters.router)
app.include_router(timeline.router)
app.include_router(world.router)
app.include_router(chat.router)
app.include_router(images.router)
app.include_router(config_api.router)
app.include_router(knowledge_map.router)
app.include_router(reviews.router)


@app.get("/api/v1/health")
def health_check():
    cfg = get_config()
    return {
        "status": "ok",
        "services": {
            "llm": {"api_base": cfg.llm.api_base, "model": cfg.llm.model},
            "embedding": {"api_base": cfg.embedding.api_base, "model": cfg.embedding.model},
            "comfyui": {"api_base": cfg.comfyui.api_base, "enabled": cfg.comfyui.enabled},
        },
    }


@app.websocket("/ws/chat/{project_id}")
async def websocket_chat(websocket: WebSocket, project_id: str):
    chat_url = str(websocket.url)
    await websocket.accept()
    try:
        log_chat_connection(project_id, chat_url)
        first_message_logged = False
        while True:
            data = await websocket.receive_json()
            content = data.get("content", "")
            chapter_id = data.get("chapter_id", "") or ""
            current_chapter_text = data.get("current_chapter_text", "")

            if not first_message_logged:
                log_chat_first_message(project_id, chat_url)
                first_message_logged = True

            user_msg_id = str(uuid.uuid4())
            assistant_msg_id = str(uuid.uuid4())
            full_response = ""

            await _send_chat_event(websocket, {"type": "stream_start", "message_id": assistant_msg_id})
            log_chat_stream_started(project_id, chat_url)

            try:
                async for chunk in chat_service.stream_response(
                    project_id=project_id,
                    user_content=content,
                    chapter_id=chapter_id,
                    current_chapter_text=current_chapter_text,
                ):
                    full_response += chunk
                    await _send_chat_event(
                        websocket,
                        {
                            "type": "stream_chunk",
                            "message_id": assistant_msg_id,
                            "content": chunk,
                        },
                    )
            except WebSocketDisconnect:
                if content or full_response:
                    await _persist_chat_exchange(
                        project_id,
                        chapter_id,
                        content,
                        full_response,
                        user_msg_id,
                        assistant_msg_id,
                    )
                raise
            except Exception as exc:
                error_msg = f"\n\n[错误] LLM 调用失败: {str(exc)}"
                full_response += error_msg
                try:
                    await _send_chat_event(
                        websocket,
                        {
                            "type": "stream_chunk",
                            "message_id": assistant_msg_id,
                            "content": error_msg,
                        },
                    )
                except WebSocketDisconnect:
                    await _persist_chat_exchange(
                        project_id,
                        chapter_id,
                        content,
                        full_response,
                        user_msg_id,
                        assistant_msg_id,
                    )
                    raise
                traceback.print_exc()

            try:
                await _send_chat_event(websocket, {"type": "stream_end", "message_id": assistant_msg_id})
            except WebSocketDisconnect:
                await _persist_chat_exchange(
                    project_id,
                    chapter_id,
                    content,
                    full_response,
                    user_msg_id,
                    assistant_msg_id,
                )
                raise

            await _persist_chat_exchange(
                project_id,
                chapter_id,
                content,
                full_response,
                user_msg_id,
                assistant_msg_id,
            )

    except WebSocketDisconnect as exc:
        log_chat_disconnect(project_id, chat_url, exc.code, exc.reason)


@app.websocket("/ws/review/{project_id}/{chapter_id}")
async def websocket_review(websocket: WebSocket, project_id: str, chapter_id: str):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            chapter_text = data.get("chapter_text", "")
            if not chapter_text:
                with get_db() as conn:
                    row = conn.execute(
                        "SELECT content_text FROM chapters WHERE id = ? AND project_id = ?",
                        (chapter_id, project_id),
                    ).fetchone()
                chapter_text = row["content_text"] if row else ""

            if not chapter_text.strip():
                await websocket.send_json({"type": "review_error", "error": "Chapter text is empty"})
                continue

            await websocket.send_json({"type": "review_started", "chapter_id": chapter_id})
            await websocket.send_json(
                {
                    "type": "review_stage",
                    "stage": "extracting",
                    "message": "Extracting claims from chapter text",
                }
            )

            try:
                result = await review_agent.review_chapter(
                    chapter_text=chapter_text,
                    project_id=project_id,
                    chapter_id=chapter_id,
                )
                await websocket.send_json(
                    {
                        "type": "review_stage",
                        "stage": "analyzing",
                        "message": "Checking consistency against project knowledge",
                    }
                )
                review = await asyncio.to_thread(
                    review_agent.persist_review,
                    chapter_id,
                    result["issues"],
                    result["summary"],
                    result["extracted_claims"],
                )
                with get_db() as conn:
                    conn.execute(
                        "UPDATE chapters SET status = 'reviewed' WHERE id = ? AND project_id = ?",
                        (chapter_id, project_id),
                    )
                await websocket.send_json({"type": "review_result", "review": review})
                await websocket.send_json({"type": "review_complete", "review_id": review["id"]})
            except Exception as exc:
                traceback.print_exc()
                await websocket.send_json({"type": "review_error", "error": str(exc)})
    except WebSocketDisconnect:
        pass


frontend_dist = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")
if os.path.isdir(frontend_dist):
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
