import { create } from "zustand";
import type { ChatConnectionState } from "../types";

export interface LocalChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  isStreaming?: boolean;
}

export interface ChatSessionState {
  messages: LocalChatMessage[];
  isStreaming: boolean;
  connectionState: ChatConnectionState;
  activeUrl: string;
  lastError: string | null;
  pendingSends: number;
}

const DEFAULT_SESSION: ChatSessionState = {
  messages: [],
  isStreaming: false,
  connectionState: "connecting",
  activeUrl: "",
  lastError: null,
  pendingSends: 0,
};

function getSessionState(
  sessions: Record<string, ChatSessionState>,
  sessionKey: string
): ChatSessionState {
  return sessions[sessionKey] ?? DEFAULT_SESSION;
}

function ensureSession(
  sessions: Record<string, ChatSessionState>,
  sessionKey: string
): Record<string, ChatSessionState> {
  if (sessions[sessionKey]) return sessions;
  return {
    ...sessions,
    [sessionKey]: { ...DEFAULT_SESSION },
  };
}

export function getChatSessionKey(projectId: string, chapterId: string): string {
  return `${projectId}:${chapterId}`;
}

export interface ChatStore {
  sessions: Record<string, ChatSessionState>;
  getSession: (sessionKey: string) => ChatSessionState;
  addMessage: (sessionKey: string, msg: LocalChatMessage) => void;
  appendToMessage: (sessionKey: string, messageId: string, content: string) => void;
  finishStreaming: (sessionKey: string, messageId?: string) => void;
  clearMessages: (sessionKey: string) => void;
  setMessages: (sessionKey: string, msgs: LocalChatMessage[]) => void;
  setStreaming: (sessionKey: string, s: boolean) => void;
  setConnectionState: (sessionKey: string, state: ChatConnectionState) => void;
  setActiveUrl: (sessionKey: string, url: string) => void;
  setLastError: (sessionKey: string, error: string | null) => void;
  setPendingSends: (sessionKey: string, pending: number) => void;
}

export const useChatStore = create<ChatStore>((set, get) => ({
  sessions: {},
  getSession: (sessionKey): ChatSessionState => getSessionState(get().sessions, sessionKey),
  addMessage: (sessionKey, msg) =>
    set((state) => {
      const sessions = ensureSession(state.sessions, sessionKey);
      const session = sessions[sessionKey];
      return {
        sessions: {
          ...sessions,
          [sessionKey]: {
            ...session,
            messages: [...session.messages, msg],
          },
        },
      };
    }),
  appendToMessage: (sessionKey, messageId, content) =>
    set((state) => {
      const sessions = ensureSession(state.sessions, sessionKey);
      const session = sessions[sessionKey];
      return {
        sessions: {
          ...sessions,
          [sessionKey]: {
            ...session,
            messages: session.messages.map((message: LocalChatMessage) =>
              message.id === messageId
                ? { ...message, content: message.content + content }
                : message
            ),
          },
        },
      };
    }),
  finishStreaming: (sessionKey, messageId) =>
    set((state) => {
      const sessions = ensureSession(state.sessions, sessionKey);
      const session = sessions[sessionKey];
      return {
        sessions: {
          ...sessions,
          [sessionKey]: {
            ...session,
            isStreaming: false,
            messages: session.messages.map((message: LocalChatMessage) =>
              !messageId || message.id === messageId
                ? { ...message, isStreaming: false }
                : message
            ),
          },
        },
      };
    }),
  clearMessages: (sessionKey) =>
    set((state) => {
      const sessions = ensureSession(state.sessions, sessionKey);
      const session = sessions[sessionKey];
      return {
        sessions: {
          ...sessions,
          [sessionKey]: {
            ...session,
            messages: [],
            isStreaming: false,
            pendingSends: 0,
          },
        },
      };
    }),
  setMessages: (sessionKey, msgs) =>
    set((state) => {
      const sessions = ensureSession(state.sessions, sessionKey);
      const session = sessions[sessionKey];
      if (session.isStreaming || session.pendingSends > 0 || session.messages.length > 0) {
        return { sessions };
      }
      return {
        sessions: {
          ...sessions,
          [sessionKey]: {
            ...session,
            messages: msgs.map((msg) => ({ ...msg, isStreaming: false })),
            isStreaming: false,
          },
        },
      };
    }),
  setStreaming: (sessionKey, s) =>
    set((state) => {
      const sessions = ensureSession(state.sessions, sessionKey);
      const session = sessions[sessionKey];
      return {
        sessions: {
          ...sessions,
          [sessionKey]: {
            ...session,
            isStreaming: s,
          },
        },
      };
    }),
  setConnectionState: (sessionKey, connectionState) =>
    set((state) => {
      const sessions = ensureSession(state.sessions, sessionKey);
      const session = sessions[sessionKey];
      return {
        sessions: {
          ...sessions,
          [sessionKey]: {
            ...session,
            connectionState,
          },
        },
      };
    }),
  setActiveUrl: (sessionKey, activeUrl) =>
    set((state) => {
      const sessions = ensureSession(state.sessions, sessionKey);
      const session = sessions[sessionKey];
      return {
        sessions: {
          ...sessions,
          [sessionKey]: {
            ...session,
            activeUrl,
          },
        },
      };
    }),
  setLastError: (sessionKey, lastError) =>
    set((state) => {
      const sessions = ensureSession(state.sessions, sessionKey);
      const session = sessions[sessionKey];
      return {
        sessions: {
          ...sessions,
          [sessionKey]: {
            ...session,
            lastError,
          },
        },
      };
    }),
  setPendingSends: (sessionKey, pendingSends) =>
    set((state) => {
      const sessions = ensureSession(state.sessions, sessionKey);
      const session = sessions[sessionKey];
      return {
        sessions: {
          ...sessions,
          [sessionKey]: {
            ...session,
            pendingSends,
          },
        },
      };
    }),
}));
