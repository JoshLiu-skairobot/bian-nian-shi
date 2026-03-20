import { beforeEach, describe, expect, it } from "vitest";
import { useChatStore } from "./chatStore";

describe("chatStore", () => {
  beforeEach(() => {
    useChatStore.setState({ sessions: {} });
  });

  it("clearMessages only affects the selected session", () => {
    const store = useChatStore.getState();
    const sessionA = "project-1:chapter-a";
    const sessionB = "project-1:chapter-b";

    store.addMessage(sessionA, {
      id: "assistant-a",
      role: "assistant",
      content: "streaming-a",
      isStreaming: true,
    });
    store.setStreaming(sessionA, true);
    store.addMessage(sessionB, { id: "assistant-b", role: "assistant", content: "keep-b" });

    store.clearMessages(sessionA);

    expect(useChatStore.getState().getSession(sessionA).messages).toEqual([]);
    expect(useChatStore.getState().getSession(sessionA).isStreaming).toBe(false);
    expect(useChatStore.getState().getSession(sessionB).messages).toEqual([
      { id: "assistant-b", role: "assistant", content: "keep-b" },
    ]);
  });

  it("setMessages loads history as non-streaming for one session", () => {
    const store = useChatStore.getState();
    const sessionA = "project-1:chapter-a";
    const sessionB = "project-1:chapter-b";

    store.addMessage(sessionB, { id: "b-1", role: "user", content: "other session" });

    store.setMessages(sessionA, [
      { id: "assistant-2", role: "assistant", content: "saved partial", isStreaming: true },
    ]);

    expect(useChatStore.getState().getSession(sessionA).messages).toEqual([
      { id: "assistant-2", role: "assistant", content: "saved partial", isStreaming: false },
    ]);
    expect(useChatStore.getState().getSession(sessionA).isStreaming).toBe(false);
    expect(useChatStore.getState().getSession(sessionB).messages).toEqual([
      { id: "b-1", role: "user", content: "other session" },
    ]);
  });

  it("setMessages does not overwrite an in-flight streaming session", () => {
    const store = useChatStore.getState();
    const sessionA = "project-1:chapter-a";

    store.addMessage(sessionA, {
      id: "assistant-live",
      role: "assistant",
      content: "partial live response",
      isStreaming: true,
    });
    store.setStreaming(sessionA, true);

    store.setMessages(sessionA, [
      { id: "assistant-db", role: "assistant", content: "persisted history" },
    ]);

    expect(useChatStore.getState().getSession(sessionA).messages).toEqual([
      {
        id: "assistant-live",
        role: "assistant",
        content: "partial live response",
        isStreaming: true,
      },
    ]);
    expect(useChatStore.getState().getSession(sessionA).isStreaming).toBe(true);
  });

  it("setMessages does not overwrite an existing completed local session", () => {
    const store = useChatStore.getState();
    const sessionA = "project-1:chapter-a";

    store.addMessage(sessionA, {
      id: "assistant-local",
      role: "assistant",
      content: "just finished locally",
    });

    store.setMessages(sessionA, [
      { id: "assistant-db", role: "assistant", content: "stale persisted history" },
    ]);

    expect(useChatStore.getState().getSession(sessionA).messages).toEqual([
      {
        id: "assistant-local",
        role: "assistant",
        content: "just finished locally",
      },
    ]);
    expect(useChatStore.getState().getSession(sessionA).isStreaming).toBe(false);
  });
});
