import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { Button, List, Input, Modal, message, Badge, Tooltip } from "antd";
import {
  PlusOutlined,
  SaveOutlined,
  DeleteOutlined,
  FileTextOutlined,
  CheckCircleOutlined,
} from "@ant-design/icons";
import { chaptersApi } from "../api/chapters";
import { reviewApi } from "../api/review";
import { useProjectStore } from "../stores/projectStore";
import { useEditorStore } from "../stores/editorStore";
import { getChatSessionKey, useChatStore, type ChatStore } from "../stores/chatStore";
import { useReviewStore, type EditorReview } from "../stores/reviewStore";
import { useWebSocket } from "../hooks/useWebSocket";
import { useReviewWebSocket } from "../hooks/useReviewWebSocket";
import RichTextEditor from "../components/editor/RichTextEditor";
import ChatPanel from "../components/chat/ChatPanel";
import ReviewPanel from "../components/review/ReviewPanel";
import type { Chapter } from "../types";

function toReviewFromSocket(
  partial: Partial<EditorReview>,
  fallbackChapterId: string
): EditorReview | null {
  const id = partial.id;
  if (!id) return null;
  return {
    id,
    chapter_id: partial.chapter_id ?? fallbackChapterId,
    summary: partial.summary ?? "",
    issues: partial.issues ?? [],
    extracted_claims: partial.extracted_claims ?? [],
    created_at: partial.created_at ?? new Date().toISOString(),
    writeback_confirmed_at: partial.writeback_confirmed_at ?? null,
  };
}

function visibleChapters(chapters: Chapter[]): Chapter[] {
  return chapters.filter((chapter) => !chapter.title.startsWith("__"));
}

function mergeChapter(chapters: Chapter[], chapter: Chapter): Chapter[] {
  const next = [...chapters.filter((item) => item.id !== chapter.id), chapter];
  return visibleChapters(next).sort((a, b) => a.order_index - b.order_index);
}

export default function ChapterEditorPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const project = useProjectStore((s) => s.currentProject);
  const { currentChapter, setCurrentChapter, setDirty, isDirty } = useEditorStore();
  const setMessages = useChatStore((s: ChatStore) => s.setMessages);
  const setCurrentProject = useProjectStore((s) => s.setCurrentProject);

  const history = useReviewStore((s) => s.history);
  const selectedReviewId = useReviewStore((s) => s.selectedReviewId);
  const isReviewing = useReviewStore((s) => s.isReviewing);
  const stage = useReviewStore((s) => s.stage);
  const stageMessages = useReviewStore((s) => s.stageMessages);
  const lastError = useReviewStore((s) => s.lastError);
  const focusedIssueId = useReviewStore((s) => s.focusedIssueId);
  const setHistory = useReviewStore((s) => s.setHistory);
  const upsertLatest = useReviewStore((s) => s.upsertLatest);
  const setSelectedReview = useReviewStore((s) => s.setSelectedReview);
  const setReviewing = useReviewStore((s) => s.setReviewing);
  const setStage = useReviewStore((s) => s.setStage);
  const pushStageMessage = useReviewStore((s) => s.pushStageMessage);
  const resetStageMessages = useReviewStore((s) => s.resetStageMessages);
  const setLastError = useReviewStore((s) => s.setLastError);
  const setFocusedIssue = useReviewStore((s) => s.setFocusedIssue);
  const markWritebackConfirmed = useReviewStore((s) => s.markWritebackConfirmed);

  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [contentJson, setContentJson] = useState("{}");
  const [contentText, setContentText] = useState("");
  const [saving, setSaving] = useState(false);
  const [newChapterModal, setNewChapterModal] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [creatingChapter, setCreatingChapter] = useState(false);
  const chaptersRequestIdRef = useRef(0);
  const chatSessionKey = useMemo(() => {
    if (!projectId || !currentChapter?.id) return "";
    return getChatSessionKey(projectId, currentChapter.id);
  }, [currentChapter?.id, projectId]);

  const {
    sendMessage,
    connected: chatConnected,
    connectionState: chatConnectionState,
    activeUrl: chatActiveUrl,
    lastError: chatLastError,
    messages: chatMessages,
    isStreaming: chatIsStreaming,
  } = useWebSocket(projectId, currentChapter?.id);

  const currentReview = useMemo(() => {
    if (history.length === 0) return null;
    if (!selectedReviewId) return history[0];
    return history.find((item) => item.id === selectedReviewId) ?? history[0];
  }, [history, selectedReviewId]);

  const loadProjectIfNeeded = useCallback(async () => {
    if (!projectId || project) return;
    try {
      const { projectsApi } = await import("../api/projects");
      const loaded = await projectsApi.get(projectId);
      setCurrentProject(loaded);
    } catch {
      message.error("Failed to load project");
    }
  }, [project, projectId, setCurrentProject]);

  const loadChapters = useCallback(async () => {
    if (!projectId) return [];
    const requestId = ++chaptersRequestIdRef.current;
    const data = await chaptersApi.list(projectId);
    const nextChapters = visibleChapters(data);
    if (requestId === chaptersRequestIdRef.current) {
      setChapters(nextChapters);
    }
    return nextChapters;
  }, [projectId]);

  const loadChatHistory = useCallback(async (chapterId: string, sessionKey: string) => {
    if (!projectId) return;
    const session = useChatStore.getState().getSession(sessionKey);
    if (session.messages.length > 0 || session.isStreaming || session.pendingSends > 0) {
      return;
    }
    try {
      const { api } = await import("../api/client");
      const msgs = await api.get<Array<{ id: string; role: "user" | "assistant"; content: string }>>(
        `/projects/${projectId}/chat?chapter_id=${encodeURIComponent(chapterId)}`
      );
      setMessages(
        sessionKey,
        msgs.map((msg) => ({ id: msg.id, role: msg.role, content: msg.content }))
      );
    } catch {
      setMessages(sessionKey, []);
    }
  }, [projectId, setMessages]);

  const loadReviews = useCallback(
    async (chapterId: string) => {
      if (!projectId) return;
      try {
        const reviews = await reviewApi.list(projectId, chapterId);
        setHistory(reviews);
      } catch {
        setHistory([]);
      }
    },
    [projectId, setHistory]
  );

  const selectChapter = useCallback(
    (chapter: Chapter) => {
      setCurrentChapter(chapter);
      setContentJson(chapter.content_json);
      setContentText(chapter.content_text);
      setDirty(false);
      setFocusedIssue(null);
    },
    [setCurrentChapter, setDirty, setFocusedIssue]
  );

  useEffect(() => {
    void loadProjectIfNeeded();
  }, [loadProjectIfNeeded]);

  useEffect(() => {
    void loadChapters();
  }, [loadChapters]);

  useEffect(() => {
    if (!currentChapter?.id || !chatSessionKey) return;
    void loadChatHistory(currentChapter.id, chatSessionKey);
  }, [chatSessionKey, currentChapter?.id, loadChatHistory]);

  useEffect(() => {
    if (chapters.length === 0 || currentChapter) return;
    selectChapter(chapters[0]);
  }, [chapters, currentChapter, selectChapter]);

  useEffect(() => {
    if (!currentChapter?.id) {
      setHistory([]);
      return;
    }
    void loadReviews(currentChapter.id);
  }, [currentChapter?.id, loadReviews, setHistory]);

  const handleSave = async () => {
    if (!projectId || !currentChapter) return;
    setSaving(true);
    try {
      const updated = await chaptersApi.update(projectId, currentChapter.id, {
        content_json: contentJson,
        content_text: contentText,
      });
      setCurrentChapter(updated);
      setDirty(false);
      setChapters((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      message.success("Chapter saved");
    } catch {
      message.error("Failed to save");
    } finally {
      setSaving(false);
    }
  };

  const handleCreateChapter = async () => {
    const title = newTitle.trim();
    if (!projectId || !title || creatingChapter) return;
    setCreatingChapter(true);
    try {
      const chapter = await chaptersApi.create(projectId, { title });
      chaptersRequestIdRef.current += 1;
      setChapters((prev) => mergeChapter(prev, chapter));
      selectChapter(chapter);
      setNewChapterModal(false);
      setNewTitle("");
      void loadChapters();
    } catch {
      message.error("Failed to create chapter");
    } finally {
      setCreatingChapter(false);
    }
  };

  const handleDeleteChapter = async (chapter: Chapter) => {
    if (!projectId) return;
    Modal.confirm({
      title: `Delete "${chapter.title}"`,
      content: "This chapter will be permanently removed.",
      okType: "danger",
      onOk: async () => {
        await chaptersApi.delete(projectId, chapter.id);
        if (currentChapter?.id === chapter.id) {
          setCurrentChapter(null);
          setHistory([]);
        }
        await loadChapters();
      },
    });
  };

  const handleApply = (text: string) => {
    const newText = contentText ? `${contentText}\n\n${text}` : text;
    setContentText(newText);

    try {
      const existing =
        contentJson && contentJson !== "{}"
          ? JSON.parse(contentJson)
          : { type: "doc", content: [] as unknown[] };
      if (!Array.isArray(existing.content)) existing.content = [];
      existing.content.push({
        type: "paragraph",
        content: [{ type: "text", text }],
      });
      setContentJson(JSON.stringify(existing));
    } catch {
      setContentJson(
        JSON.stringify({
          type: "doc",
          content: [{ type: "paragraph", content: [{ type: "text", text: newText }] }],
        })
      );
    }

    setDirty(true);
    message.success("Applied to editor");
  };

  const handleEditorChange = (json: string, text: string) => {
    setContentJson(json);
    setContentText(text);
    setDirty(true);
  };

  const handleReviewStarted = useCallback(
    (reviewId?: string) => {
      setReviewing(true);
      setStage("started");
      setLastError("");
      resetStageMessages();
      pushStageMessage(reviewId ? `Review started (${reviewId})` : "Review started");
    },
    [pushStageMessage, resetStageMessages, setLastError, setReviewing, setStage]
  );

  const handleReviewStage = useCallback(
    (nextStage: string, stageMessage: string) => {
      setStage(nextStage || "running");
      if (stageMessage) pushStageMessage(stageMessage);
    },
    [pushStageMessage, setStage]
  );

  const handleReviewResult = useCallback(
    (partial: Partial<EditorReview>) => {
      if (!currentChapter?.id) return;
      const review = toReviewFromSocket(partial, currentChapter.id);
      if (!review) return;
      upsertLatest(review);
      if (review.summary) pushStageMessage("Summary ready");
    },
    [currentChapter?.id, pushStageMessage, upsertLatest]
  );

  const handleReviewComplete = useCallback(
    (partial: Partial<EditorReview>, reviewId?: string) => {
      if (!currentChapter?.id) return;
      const fromPayload = toReviewFromSocket(
        { ...partial, id: partial.id ?? reviewId },
        currentChapter.id
      );
      if (fromPayload) upsertLatest(fromPayload);
      setReviewing(false);
      setStage("complete");
      pushStageMessage("Review complete");
      void loadReviews(currentChapter.id);
    },
    [currentChapter?.id, loadReviews, pushStageMessage, setReviewing, setStage, upsertLatest]
  );

  const handleReviewError = useCallback(
    (err: string) => {
      setReviewing(false);
      setStage("error");
      setLastError(err);
      pushStageMessage(err);
    },
    [pushStageMessage, setLastError, setReviewing, setStage]
  );

  const { connected: reviewConnected, startReview } = useReviewWebSocket({
    projectId,
    chapterId: currentChapter?.id,
    onStarted: handleReviewStarted,
    onStage: handleReviewStage,
    onResult: handleReviewResult,
    onComplete: handleReviewComplete,
    onError: handleReviewError,
  });

  const handleStartReview = () => {
    if (!currentChapter) return;
    setLastError("");
    resetStageMessages();
    const sent = startReview(contentText);
    if (!sent) {
      setReviewing(false);
      setStage("error");
      setLastError("Review channel is not connected");
    }
  };

  const handleConfirmWriteback = async () => {
    if (!projectId || !currentChapter?.id || !currentReview) return;
    try {
      const result = await reviewApi.confirmWriteback(
        projectId,
        currentChapter.id,
        currentReview.id
      );
      const when =
        result.writeback_confirmed_at ?? result.confirmed_at ?? new Date().toISOString();
      markWritebackConfirmed(currentReview.id, when);
      message.success("Review writeback confirmed");
    } catch {
      message.error("Failed to confirm writeback");
    }
  };

  return (
    <div style={{ display: "flex", height: "calc(100vh - 64px)", gap: 8 }}>
      <div
        style={{
          width: 220,
          background: "#fff",
          borderRadius: 8,
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            padding: "8px 12px",
            borderBottom: "1px solid #f0f0f0",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <strong>Chapters</strong>
          <Button
            size="small"
            type="text"
            icon={<PlusOutlined />}
            onClick={() => setNewChapterModal(true)}
          />
        </div>
        <div style={{ flex: 1, overflow: "auto" }}>
          <List
            size="small"
            dataSource={chapters}
            renderItem={(chapter) => (
              <List.Item
                style={{
                  cursor: "pointer",
                  padding: "6px 12px",
                  background: currentChapter?.id === chapter.id ? "#e6f4ff" : "transparent",
                }}
                onClick={() => selectChapter(chapter)}
                actions={[
                  <DeleteOutlined
                    key="del"
                    style={{ fontSize: 12, color: "#999" }}
                    onClick={(event) => {
                      event.stopPropagation();
                      void handleDeleteChapter(chapter);
                    }}
                  />,
                ]}
              >
                <div
                  style={{ display: "flex", alignItems: "center", gap: 6, overflow: "hidden" }}
                >
                  <FileTextOutlined style={{ fontSize: 12, color: "#999" }} />
                  <span
                    style={{
                      fontSize: 13,
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                    }}
                  >
                    {chapter.title}
                  </span>
                  {chapter.status === "reviewed" && (
                    <Tooltip title="Reviewed">
                      <CheckCircleOutlined style={{ color: "#52c41a", fontSize: 11 }} />
                    </Tooltip>
                  )}
                </div>
              </List.Item>
            )}
          />
        </div>
      </div>

      <div
        style={{
          flex: 1,
          background: "#fff",
          borderRadius: 8,
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            padding: "8px 16px",
            borderBottom: "1px solid #f0f0f0",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <span style={{ fontWeight: "bold" }}>
            {currentChapter?.title || "Select a chapter"}
            {isDirty && <Badge status="warning" style={{ marginLeft: 8 }} />}
          </span>
          <div style={{ display: "flex", gap: 8 }}>
            <span style={{ color: "#999", fontSize: 12 }}>{contentText.length} chars</span>
            <Button
              size="small"
              type="primary"
              icon={<SaveOutlined />}
              onClick={handleSave}
              loading={saving}
              disabled={!isDirty}
            >
              Save
            </Button>
          </div>
        </div>
        <div style={{ flex: 1, overflow: "auto" }}>
          {currentChapter ? (
            <RichTextEditor
              content={contentJson}
              onChange={handleEditorChange}
              reviewIssues={currentReview?.issues ?? []}
              activeIssueId={focusedIssueId}
              onIssueFocus={setFocusedIssue}
            />
          ) : (
            <div style={{ padding: 40, textAlign: "center", color: "#999" }}>
              Select or create a chapter to begin.
            </div>
          )}
        </div>
      </div>

      <div style={{ width: 360, display: "flex", flexDirection: "column", gap: 8 }}>
        <div style={{ flex: "0 0 56%", background: "#fff", borderRadius: 8, overflow: "hidden" }}>
          <ReviewPanel
            chapterSelected={Boolean(currentChapter)}
            connected={reviewConnected}
            isReviewing={isReviewing}
            stage={stage}
            stageMessages={stageMessages}
            lastError={lastError}
            currentReview={currentReview}
            history={history}
            focusedIssueId={focusedIssueId}
            onStartReview={handleStartReview}
            onIssueHover={setFocusedIssue}
            onIssueFocus={setFocusedIssue}
            onSelectReview={setSelectedReview}
            onConfirmWriteback={handleConfirmWriteback}
          />
        </div>
        <div style={{ flex: 1, background: "#fff", borderRadius: 8, overflow: "hidden" }}>
          <ChatPanel
            onSend={(text) => sendMessage(text, contentText)}
            onApply={handleApply}
            messages={chatMessages}
            isStreaming={chatIsStreaming}
            connected={chatConnected}
            connectionState={chatConnectionState}
            activeUrl={chatActiveUrl}
            lastError={chatLastError}
          />
        </div>
      </div>

      <Modal
        title="New Chapter"
        open={newChapterModal}
        onCancel={() => setNewChapterModal(false)}
        onOk={handleCreateChapter}
        confirmLoading={creatingChapter}
        okButtonProps={{ disabled: !newTitle.trim() || creatingChapter }}
        cancelButtonProps={{ disabled: creatingChapter }}
      >
        <Input
          placeholder="Chapter title"
          value={newTitle}
          onChange={(event) => setNewTitle(event.target.value)}
          onPressEnter={() => {
            void handleCreateChapter();
          }}
          disabled={creatingChapter}
        />
      </Modal>
    </div>
  );
}
