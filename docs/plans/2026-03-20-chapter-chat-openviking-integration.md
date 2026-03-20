# Chapter-Scoped Chat And OpenViking Integration Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Decouple the literary editor from brittle project-scoped chat state so each chapter owns an independent assistant conversation, background streaming continues across page changes, and OpenViking integration behaves consistently with UTF-8-safe I/O and less lock contention.

**Architecture:** Move assistant chat from project scope to chapter-session scope in both SQLite and OpenViking prompt assembly. Introduce a frontend chat-session registry that owns WebSocket connections and streaming state outside page lifecycle, then bind chapter pages to those persistent sessions. Harden backend OpenViking access by normalizing UTF-8 file handling, isolating shared service access, and reducing request-path coupling to long-running sync work.

**Tech Stack:** FastAPI, SQLite, httpx streaming, Zustand, React 19, Vitest, unittest

---

### Task 1: Redesign chat persistence for chapter-scoped sessions

**Files:**
- Modify: `literary_editor/backend/app/database.py`
- Modify: `literary_editor/backend/app/schemas/chat.py`
- Modify: `literary_editor/backend/app/routers/chat.py`
- Modify: `literary_editor/backend/app/services/chat_service.py`
- Modify: `literary_editor/backend/app/main.py`
- Test: `literary_editor/backend/tests/test_chat_logging.py`
- Create: `literary_editor/backend/tests/test_chat_service_chapter_scope.py`

**Step 1: Write the failing backend tests**

Add backend tests that prove:
- chat history is stored and queried by `chapter_id`, not only `project_id`
- `ChatService._load_chat_history()` only returns records for the active chapter
- REST history listing and clearing support chapter filtering
- WebSocket chat persistence includes chapter identity for both user and assistant messages

**Step 2: Run the targeted backend tests to verify they fail**

Run: `uv run python -m unittest literary_editor.backend.tests.test_chat_service_chapter_scope literary_editor.backend.tests.test_chat_logging -v`
Expected: FAIL because `chat_messages` has no `chapter_id` support and chat service still queries by project scope

**Step 3: Implement the minimal backend schema and service changes**

Implement:
- add `chapter_id` column plus supporting index and backward-compatible initialization logic
- include `chapter_id` in chat schemas and row mapping
- change chat REST endpoints to optionally require/filter by chapter
- thread `chapter_id` through the WebSocket payload, stream pipeline, and persistence
- update prompt assembly so chat history is chapter-local while project knowledge remains project-wide

**Step 4: Run the targeted backend tests to verify they pass**

Run: `uv run python -m unittest literary_editor.backend.tests.test_chat_service_chapter_scope literary_editor.backend.tests.test_chat_logging -v`
Expected: PASS

**Step 5: Commit**

Commit message: `feat: scope assistant chat history by chapter`

### Task 2: Keep streaming alive across navigation with a persistent frontend chat session registry

**Files:**
- Modify: `literary_editor/frontend/src/stores/chatStore.ts`
- Modify: `literary_editor/frontend/src/stores/chatStore.test.ts`
- Modify: `literary_editor/frontend/src/hooks/useWebSocket.ts`
- Modify: `literary_editor/frontend/src/hooks/useWebSocket.lifecycle.test.tsx`
- Modify: `literary_editor/frontend/src/components/chat/ChatPanel.tsx`
- Modify: `literary_editor/frontend/src/components/chat/ChatPanel.test.tsx`
- Modify: `literary_editor/frontend/src/pages/ChapterEditorPage.tsx`
- Modify: `literary_editor/frontend/src/types/index.ts`

**Step 1: Write the failing frontend tests**

Add or update tests that prove:
- chat state is keyed by session or chapter instead of one global message array
- switching away from a chapter does not clear or terminate the in-flight assistant response for that chapter
- returning to the chapter shows the same streamed content and streaming flag
- `useWebSocket` can send chapter-scoped payloads and does not rely on the mounted page component to keep the stream alive

**Step 2: Run the targeted frontend tests to verify they fail**

Run: `npm test -- --run src/stores/chatStore.test.ts src/hooks/useWebSocket.lifecycle.test.tsx src/components/chat/ChatPanel.test.tsx`
Work from: `literary_editor/frontend`
Expected: FAIL because the current store is global and cleanup tears down the socket on page unmount

**Step 3: Implement the minimal persistent session layer**

Implement:
- a session-aware chat store keyed by `projectId + chapterId`
- per-session message lists, connection status, streaming metadata, and pending sends
- a WebSocket/session manager that reference-counts subscribers so navigation does not close the underlying stream when a session still exists
- chapter page binding that loads history for the active chapter and subscribes to its session rather than clearing global chat state
- UI updates so `ChatPanel` renders the active chapter session only

**Step 4: Run the targeted frontend tests to verify they pass**

Run: `npm test -- --run src/stores/chatStore.test.ts src/hooks/useWebSocket.lifecycle.test.tsx src/components/chat/ChatPanel.test.tsx`
Work from: `literary_editor/frontend`
Expected: PASS

**Step 5: Commit**

Commit message: `feat: persist chapter chat streams across navigation`

### Task 3: Harden OpenViking integration around UTF-8 and shared access

**Files:**
- Modify: `literary_editor/backend/app/config.py`
- Modify: `literary_editor/backend/app/services/memory_service.py`
- Modify: `literary_editor/backend/app/services/knowledge_sync.py`
- Modify: `literary_editor/backend/app/services/knowledge_graph_service.py`
- Modify: `common/recipe.py`
- Modify: `mcp_server.py`
- Test: `literary_editor/backend/tests/test_knowledge_sync_singleton.py`
- Create: `literary_editor/backend/tests/test_openviking_utf8_and_locking.py`

**Step 1: Write the failing integration-hardening tests**

Add tests that prove:
- config files are always read as UTF-8
- OpenViking-facing helpers preserve Chinese content without mojibake
- shared service creation is serialized, but normal calls are not unnecessarily blocked behind a coarse global lock
- request-path helpers degrade safely when OpenViking is unavailable

**Step 2: Run the targeted backend tests to verify they fail**

Run: `uv run python -m unittest literary_editor.backend.tests.test_knowledge_sync_singleton literary_editor.backend.tests.test_openviking_utf8_and_locking -v`
Expected: FAIL because some config/resource reads still rely on platform defaults and service access is overly coupled

**Step 3: Implement the minimal OpenViking hardening**

Implement:
- explicit `encoding="utf-8"` for config/resource file reads on all OpenViking entry points
- reusable safe client/service access helpers with narrow locking only around singleton initialization/replacement
- comments or helper naming that make the lock boundary obvious
- graceful fallbacks that keep editor features usable when OpenViking errors out

**Step 4: Run the targeted backend tests to verify they pass**

Run: `uv run python -m unittest literary_editor.backend.tests.test_knowledge_sync_singleton literary_editor.backend.tests.test_openviking_utf8_and_locking -v`
Expected: PASS

**Step 5: Commit**

Commit message: `fix: harden openviking utf8 and shared service access`

### Task 4: End-to-end verification and cleanup

**Files:**
- Modify as needed based on review feedback from previous tasks

**Step 1: Run backend verification**

Run: `uv run python -m unittest discover literary_editor/backend/tests -v`
Expected: PASS

**Step 2: Run frontend verification**

Run: `npm test`
Work from: `literary_editor/frontend`
Expected: PASS

**Step 3: Run frontend build**

Run: `npm run build`
Work from: `literary_editor/frontend`
Expected: PASS

**Step 4: Manual sanity checks**

Verify:
- chapter A and chapter B show distinct chat histories
- sending a message in chapter A and navigating away does not lose the in-flight streamed response
- navigating back to chapter A shows the completed assistant output
- OpenViking-backed operations still return promptly when sync/search is slow or unavailable

**Step 5: Commit**

Commit message: `test: verify chapter chat persistence and openviking integration`

## Notes

- This repository currently has no initial git commit, so the normal `git worktree` workflow from the skill cannot be used yet. Execute in the current workspace and avoid destructive git operations.
- Keep project-level knowledge retrieval intact. Only chat history/session state becomes chapter-scoped.
- Preserve backward compatibility for existing project-level chat rows where practical by treating missing `chapter_id` as legacy history rather than crashing.
