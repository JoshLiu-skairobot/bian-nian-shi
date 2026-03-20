import { useCallback, useEffect, useMemo } from "react";
import { getChatWebSocketUrls } from "../api/websocket";
import {
  getChatSessionKey,
  useChatStore,
  type ChatStore,
  type LocalChatMessage,
} from "../stores/chatStore";
import type { ChatConnectionState, WsMessage } from "../types";

export class WebSocketDialPlan {
  private index = 0;
  private state: ChatConnectionState;
  private readonly urls: string[];

  constructor(urls: string[]) {
    this.urls = urls;
    this.state = urls.length > 0 ? "connecting" : "error";
  }

  get currentUrl() {
    if (!this.urls.length) return "";
    return this.urls[this.index];
  }

  get connectionState() {
    return this.state;
  }

  markConnected() {
    this.state = "connected";
  }

  markRetrying() {
    this.state = "retrying";
  }

  markConnecting() {
    if (!this.urls.length) {
      this.state = "error";
      return;
    }
    this.state = "connecting";
  }

  advanceOnFailure(opened: boolean): boolean {
    if (opened) {
      this.reset("retrying");
      return true;
    }
    if (this.index < this.urls.length - 1) {
      this.index += 1;
      this.markConnecting();
      return true;
    }
    this.reset("retrying");
    return true;
  }

  reset(state?: ChatConnectionState) {
    this.index = 0;
    if (state) {
      this.state = state;
      return;
    }
    this.state = this.urls.length > 0 ? "connecting" : "error";
  }

  hasCandidates() {
    return this.urls.length > 0;
  }
}

interface SessionRuntime {
  key: string;
  projectId: string;
  chapterId: string;
  dialPlan: WebSocketDialPlan;
  ws: WebSocket | null;
  reconnectTimer: number | null;
  pendingPayloads: string[];
  subscribers: number;
  disposed: boolean;
}

const sessionRuntimes = new Map<string, SessionRuntime>();

function getActions() {
  return useChatStore.getState();
}

function getSessionMessages(sessionKey: string) {
  return getActions().getSession(sessionKey).messages;
}

function updatePendingCounter(runtime: SessionRuntime) {
  getActions().setPendingSends(runtime.key, runtime.pendingPayloads.length);
}

function ensureAssistantMessage(sessionKey: string, messageId: string) {
  const messages = getSessionMessages(sessionKey);
  const exists = messages.some((message) => message.id === messageId);
  if (exists) return;

  const assistantMessage: LocalChatMessage = {
    id: messageId,
    role: "assistant",
    content: "",
    isStreaming: true,
  };
  getActions().addMessage(sessionKey, assistantMessage);
}

function cleanupRuntime(runtime: SessionRuntime) {
  runtime.disposed = true;
  if (runtime.reconnectTimer) {
    window.clearTimeout(runtime.reconnectTimer);
    runtime.reconnectTimer = null;
  }
  if (runtime.ws) {
    runtime.ws.close();
    runtime.ws = null;
  }
  sessionRuntimes.delete(runtime.key);
}

function maybeDisposeRuntime(runtime: SessionRuntime) {
  const session = getActions().getSession(runtime.key);
  if (runtime.subscribers > 0) return;
  if (session.isStreaming) return;
  if (runtime.pendingPayloads.length > 0) return;
  cleanupRuntime(runtime);
}

function connectRuntime(runtime: SessionRuntime) {
  const existing = runtime.ws;
  if (
    existing &&
    (existing.readyState === WebSocket.OPEN || existing.readyState === WebSocket.CONNECTING)
  ) {
    return;
  }

  if (!runtime.dialPlan.hasCandidates()) {
    getActions().setConnectionState(runtime.key, "error");
    getActions().setLastError(runtime.key, "no candidate WebSocket URLs available");
    return;
  }

  runtime.dialPlan.markConnecting();
  getActions().setConnectionState(runtime.key, runtime.dialPlan.connectionState);
  getActions().setActiveUrl(runtime.key, runtime.dialPlan.currentUrl);

  const socket = new WebSocket(runtime.dialPlan.currentUrl);
  runtime.ws = socket;
  let opened = false;

  socket.onopen = () => {
    if (runtime.disposed || runtime.ws !== socket) {
      socket.close();
      return;
    }
    opened = true;
    runtime.dialPlan.markConnected();
    getActions().setConnectionState(runtime.key, "connected");
    getActions().setLastError(runtime.key, null);
    getActions().setActiveUrl(runtime.key, runtime.dialPlan.currentUrl);
    const queued = runtime.pendingPayloads.splice(0);
    updatePendingCounter(runtime);
    for (const payload of queued) {
      socket.send(payload);
    }
  };

  socket.onmessage = (event) => {
    if (runtime.disposed || runtime.ws !== socket) return;
    const msg: WsMessage = JSON.parse(event.data);
    switch (msg.type) {
      case "stream_start":
        getActions().setStreaming(runtime.key, true);
        getActions().addMessage(runtime.key, {
          id: msg.message_id,
          role: "assistant",
          content: "",
          isStreaming: true,
        });
        break;
      case "stream_chunk":
        ensureAssistantMessage(runtime.key, msg.message_id);
        getActions().appendToMessage(runtime.key, msg.message_id, msg.content);
        break;
      case "stream_end":
        getActions().finishStreaming(runtime.key, msg.message_id);
        maybeDisposeRuntime(runtime);
        break;
      default:
        break;
    }
  };

  socket.onerror = (event) => {
    if (runtime.disposed || runtime.ws !== socket) return;
    const eventWithMessage = event as Event & { message?: string };
    const reason =
      typeof eventWithMessage.message === "string" && eventWithMessage.message
        ? eventWithMessage.message
        : event.type;
    getActions().setLastError(runtime.key, reason);
    socket.close();
  };

  socket.onclose = () => {
    if (runtime.ws !== socket) return;
    runtime.ws = null;
    getActions().finishStreaming(runtime.key);

    if (runtime.disposed) return;

    const shouldReconnect =
      runtime.subscribers > 0 || runtime.pendingPayloads.length > 0 || getActions().getSession(runtime.key).isStreaming;

    if (!shouldReconnect) {
      maybeDisposeRuntime(runtime);
      return;
    }

    const rotated = runtime.dialPlan.advanceOnFailure(opened);
    if (!rotated) {
      getActions().setConnectionState(runtime.key, "error");
      getActions().setLastError(runtime.key, "unable to connect to the assistant chat backend");
      return;
    }

    getActions().setConnectionState(runtime.key, runtime.dialPlan.connectionState);
    getActions().setActiveUrl(runtime.key, runtime.dialPlan.currentUrl);
    const delay = opened ? 2000 : 250;
    runtime.reconnectTimer = window.setTimeout(() => {
      runtime.reconnectTimer = null;
      connectRuntime(runtime);
    }, delay);
  };
}

function getOrCreateRuntime(projectId: string, chapterId: string) {
  const key = getChatSessionKey(projectId, chapterId);
  const existing = sessionRuntimes.get(key);
  if (existing) return existing;

  const runtime: SessionRuntime = {
    key,
    projectId,
    chapterId,
    dialPlan: new WebSocketDialPlan(getChatWebSocketUrls(projectId)),
    ws: null,
    reconnectTimer: null,
    pendingPayloads: [],
    subscribers: 0,
    disposed: false,
  };
  sessionRuntimes.set(key, runtime);
  return runtime;
}

export interface UseWebSocketResult {
  sendMessage: (content: string, currentChapterText?: string) => boolean;
  connected: boolean;
  connectionState: ChatConnectionState;
  activeUrl: string;
  lastError: string | null;
  messages: LocalChatMessage[];
  isStreaming: boolean;
}

export function useWebSocket(
  projectId: string | undefined,
  chapterId: string | undefined
): UseWebSocketResult {
  const sessionKey = useMemo(() => {
    if (!projectId || !chapterId) return "";
    return getChatSessionKey(projectId, chapterId);
  }, [projectId, chapterId]);

  const sessionState = useChatStore((state: ChatStore) =>
    sessionKey ? state.getSession(sessionKey) : state.getSession("__inactive__")
  );

  useEffect(() => {
    if (!projectId || !chapterId) return;

    const runtime = getOrCreateRuntime(projectId, chapterId);
    runtime.subscribers += 1;
    connectRuntime(runtime);

    return () => {
      runtime.subscribers = Math.max(0, runtime.subscribers - 1);
      maybeDisposeRuntime(runtime);
    };
  }, [projectId, chapterId]);

  const sendMessage = useCallback(
    (content: string, currentChapterText?: string) => {
      if (!projectId || !chapterId || !sessionKey) return false;
      const runtime = getOrCreateRuntime(projectId, chapterId);
      const payload = JSON.stringify({
        type: "chat_message",
        chapter_id: chapterId,
        content,
        context_mode: "auto",
        current_chapter_text: currentChapterText || "",
      });

      getActions().addMessage(sessionKey, {
        id: crypto.randomUUID(),
        role: "user",
        content,
      });

      const socket = runtime.ws;
      if (socket && socket.readyState === WebSocket.OPEN) {
        socket.send(payload);
        return true;
      }

      runtime.pendingPayloads.push(payload);
      updatePendingCounter(runtime);
      getActions().setLastError(sessionKey, null);
      getActions().setConnectionState(sessionKey, "retrying");
      connectRuntime(runtime);
      return true;
    },
    [chapterId, projectId, sessionKey]
  );

  return {
    sendMessage,
    connected: sessionState.connectionState === "connected",
    connectionState: sessionState.connectionState,
    activeUrl: sessionState.activeUrl,
    lastError: sessionState.lastError,
    messages: sessionState.messages,
    isStreaming: sessionState.isStreaming,
  };
}
