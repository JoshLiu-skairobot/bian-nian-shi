"""
Chat Service - Orchestrates LLM streaming with OpenViking context retrieval.

Flow:
1. Receive user message
2. Load chat history from DB
3. Gather context: current chapter text + characters + world + timeline
4. Query OpenViking for semantically relevant memory (if available)
5. Build system prompt with all context
6. Stream LLM response
7. Persist both user and assistant messages
"""

import asyncio
import json
from datetime import datetime
from typing import AsyncGenerator, Dict, List, Optional

from ..config import get_config
from ..database import get_db
from .llm_service import LLMService


SYSTEM_PROMPT_TEMPLATE = """你是一位专业的文学编辑助手，正在协助用户创作小说。你的任务是根据用户的指示生成、修改或优化小说内容。
请遵循以下原则：
1. 保持与已有设定的一致性，包括角色、世界观和时间线。
2. 文风流畅自然，符合小说类型与整体风格。
3. 角色对话要符合其性格特征。
4. 注意情节逻辑和上下文连贯性。
5. 直接输出小说内容，不要添加多余解释或标记。

{project_context}"""


class ChatService:
    """Orchestrates LLM chat with project context."""

    def __init__(self):
        self.llm = LLMService()
        self._memory_service = None

    def _get_memory_service(self):
        """Lazy-init memory service (OpenViking may not be available)."""
        if self._memory_service is None:
            try:
                from .memory_service import MemoryService

                cfg = get_config()
                self._memory_service = MemoryService(cfg.ov_config_path, cfg.ov_data_path)
            except Exception:
                pass
        return self._memory_service

    def _load_chat_history(
        self,
        project_id: str,
        chapter_id: str = "",
        limit: int = 20,
    ) -> List[Dict[str, str]]:
        """Load recent chat history from DB as messages array."""
        with get_db() as conn:
            if chapter_id:
                rows = conn.execute(
                    "SELECT role, content FROM chat_messages WHERE project_id = ? AND chapter_id = ? ORDER BY created_at DESC LIMIT ?",
                    (project_id, chapter_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT role, content FROM chat_messages WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
                    (project_id, limit),
                ).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def _load_project_context(self, project_id: str) -> str:
        """Build context string from project's structured data (SQLite)."""
        parts = []

        with get_db() as conn:
            proj = conn.execute(
                "SELECT title, genre, synopsis FROM projects WHERE id = ?",
                (project_id,),
            ).fetchone()
            if proj:
                parts.append(
                    f"【小说信息】\n标题：{proj['title']}\n类型：{proj['genre']}\n简介：{proj['synopsis']}"
                )

            chars = conn.execute(
                "SELECT name, aliases, description, personality, background, relationships FROM characters WHERE project_id = ?",
                (project_id,),
            ).fetchall()
            if chars:
                char_lines = []
                for c in chars:
                    line = f"- {c['name']}"
                    if c["personality"]:
                        line += f"（性格：{c['personality'][:80]}）"
                    if c["description"]:
                        line += f"（外貌：{c['description'][:80]}）"
                    char_lines.append(line)
                parts.append("【角色设定】\n" + "\n".join(char_lines))

            world_row = conn.execute(
                "SELECT content_text FROM chapters WHERE project_id = ? AND title = '__world_building__'",
                (project_id,),
            ).fetchone()
            if world_row and world_row["content_text"]:
                try:
                    world = json.loads(world_row["content_text"])
                    world_lines = []
                    labels = {
                        "geography": "地理",
                        "magic_system": "力量体系",
                        "politics": "政治",
                        "technology": "科技",
                        "customs": "风俗",
                        "history": "历史",
                        "other": "其他",
                    }
                    for key, label in labels.items():
                        val = world.get(key, "")
                        if val:
                            world_lines.append(f"{label}：{val[:150]}")
                    if world_lines:
                        parts.append("【世界观】\n" + "\n".join(world_lines))
                except (json.JSONDecodeError, TypeError):
                    pass

            events = conn.execute(
                "SELECT label, description FROM timeline_events WHERE project_id = ? ORDER BY order_index LIMIT 20",
                (project_id,),
            ).fetchall()
            if events:
                event_lines = [f"- {e['label']}：{e['description'][:100]}" for e in events]
                parts.append("【编年史/时间线】\n" + "\n".join(event_lines))

            chs = conn.execute(
                "SELECT title, order_index, word_count, status FROM chapters WHERE project_id = ? AND title NOT LIKE '__%' ORDER BY order_index",
                (project_id,),
            ).fetchall()
            if chs:
                ch_lines = [
                    f"第{c['order_index'] + 1}章 {c['title']}（{c['word_count']}字，{c['status']}）"
                    for c in chs
                ]
                parts.append("【已有章节】\n" + "\n".join(ch_lines))

        return "\n\n".join(parts) if parts else ""

    def _search_memory(self, project_id: str, query: str) -> str:
        """Query OpenViking for semantically relevant memory."""
        mem = self._get_memory_service()
        if not mem:
            return ""

        try:
            results = mem.search_project(project_id, query, top_k=3, score_threshold=0.3)
            if not results:
                return ""
            context_parts = []
            for r in results:
                content = r["content"]
                if len(content) > 500:
                    content = content[:500] + "..."
                context_parts.append(f"[来源: {r['uri']}]\n{content}")
            return "【相关记忆（语义检索）】\n" + "\n\n".join(context_parts)
        except Exception:
            return ""

    def _build_messages(
        self,
        project_id: str,
        user_content: str,
        chat_history: List[Dict[str, str]],
        current_chapter_text: str = "",
    ) -> List[Dict[str, str]]:
        """Assemble the full messages array for the LLM call."""
        project_context = self._load_project_context(project_id)

        memory_context = ""
        try:
            memory_context = self._search_memory(project_id, user_content)
        except Exception:
            pass

        chapter_context = ""
        if current_chapter_text:
            truncated = current_chapter_text[:3000]
            if len(current_chapter_text) > 3000:
                truncated += f"\n...（共{len(current_chapter_text)}字，已截断）"
            chapter_context = f"【当前章节内容】\n{truncated}"

        all_context = "\n\n".join(filter(None, [project_context, memory_context, chapter_context]))
        system_prompt = SYSTEM_PROMPT_TEMPLATE.format(project_context=all_context)

        messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
        if chat_history:
            messages.extend(chat_history[-16:])
        messages.append({"role": "user", "content": user_content})
        return messages

    async def stream_response(
        self,
        project_id: str,
        user_content: str,
        chapter_id: str = "",
        current_chapter_text: str = "",
    ) -> AsyncGenerator[str, None]:
        """Stream LLM response with full project context."""
        chat_history = await asyncio.to_thread(self._load_chat_history, project_id, chapter_id)
        messages = await asyncio.to_thread(
            self._build_messages,
            project_id,
            user_content,
            chat_history,
            current_chapter_text,
        )

        async for chunk in self.llm.stream_chat(messages):
            yield chunk

    def save_messages(
        self,
        project_id: str,
        chapter_id: str,
        user_content: str,
        assistant_content: str,
        user_msg_id: str,
        assistant_msg_id: str,
        context_sources: Optional[List[str]] = None,
    ):
        """Persist user and assistant messages to DB."""
        now = datetime.utcnow().isoformat()
        sources_json = json.dumps(context_sources or [], ensure_ascii=False)

        with get_db() as conn:
            conn.execute(
                "INSERT INTO chat_messages (id, project_id, chapter_id, role, content, context_sources, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (user_msg_id, project_id, chapter_id, "user", user_content, "[]", now),
            )
            conn.execute(
                "INSERT INTO chat_messages (id, project_id, chapter_id, role, content, context_sources, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (assistant_msg_id, project_id, chapter_id, "assistant", assistant_content, sources_json, now),
            )
