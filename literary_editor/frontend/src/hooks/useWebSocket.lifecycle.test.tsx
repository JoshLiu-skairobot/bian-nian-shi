// @vitest-environment jsdom
import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useWebSocket } from "./useWebSocket";
import { useChatStore } from "../stores/chatStore";

vi.mock("../api/websocket", () => ({
  getChatWebSocketUrls: vi.fn((projectId: string) => [`ws://socket/${projectId}`]),
}));

class FakeWebSocket {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static readonly CLOSING = 2;
  static readonly CLOSED = 3;
  static instances: FakeWebSocket[] = [];

  readonly url: string;
  readyState = FakeWebSocket.CONNECTING;
  sent: string[] = [];
  onopen: ((event: Event) => void) | null = null;
  onmessage: ((event: MessageEvent<string>) => void) | null = null;
  onerror: ((event: Event) => void) | null = null;
  onclose: ((event: CloseEvent) => void) | null = null;
  closeCalls = 0;

  constructor(url: string) {
    this.url = url;
    FakeWebSocket.instances.push(this);
  }

  send(payload: string) {
    this.sent.push(payload);
  }

  close() {
    this.closeCalls += 1;
    this.readyState = FakeWebSocket.CLOSED;
  }

  emitOpen() {
    this.readyState = FakeWebSocket.OPEN;
    this.onopen?.(new Event("open"));
  }

  emitMessage(payload: string) {
    this.onmessage?.(new MessageEvent("message", { data: payload }));
  }
}

describe("useWebSocket lifecycle", () => {
  beforeEach(() => {
    FakeWebSocket.instances = [];
    vi.stubGlobal("WebSocket", FakeWebSocket);
    useChatStore.setState({ sessions: {} });
  });

  it("keeps an in-flight stream alive across unmount and remount for the same chapter session", () => {
    const first = renderHook(() => useWebSocket("project-a", "chapter-1"));

    const firstSocket = FakeWebSocket.instances[0];
    if (!firstSocket) {
      throw new Error("Expected an initial websocket instance");
    }

    act(() => {
      firstSocket.emitOpen();
    });

    act(() => {
      firstSocket.emitMessage(JSON.stringify({ type: "stream_start", message_id: "m-1" }));
      firstSocket.emitMessage(
        JSON.stringify({ type: "stream_chunk", message_id: "m-1", content: "Streaming..." })
      );
    });

    expect(first.result.current.isStreaming).toBe(true);
    expect(first.result.current.messages).toEqual([
      { id: "m-1", role: "assistant", content: "Streaming...", isStreaming: true },
    ]);

    act(() => {
      first.unmount();
    });

    expect(firstSocket.closeCalls).toBe(0);

    const second = renderHook(() => useWebSocket("project-a", "chapter-1"));

    expect(second.result.current.isStreaming).toBe(true);
    expect(second.result.current.messages).toEqual([
      { id: "m-1", role: "assistant", content: "Streaming...", isStreaming: true },
    ]);

    act(() => {
      firstSocket.emitMessage(JSON.stringify({ type: "stream_end", message_id: "m-1" }));
    });

    expect(second.result.current.isStreaming).toBe(false);
    second.unmount();
    expect(firstSocket.closeCalls).toBe(1);
  });

  it("queues a send until the replacement websocket is open and includes chapter_id", () => {
    const { result } = renderHook(() => useWebSocket("project-a", "chapter-1"));

    const firstSocket = FakeWebSocket.instances[0];
    if (!firstSocket) {
      throw new Error("Expected an initial websocket instance");
    }

    act(() => {
      firstSocket.emitOpen();
    });

    firstSocket.readyState = FakeWebSocket.CLOSED;

    let sent = false;
    act(() => {
      sent = result.current.sendMessage("Hello queued", "Chapter body");
    });

    expect(sent).toBe(true);
    expect(FakeWebSocket.instances.length).toBeGreaterThanOrEqual(2);

    const replacementSocket = FakeWebSocket.instances.at(-1);
    if (!replacementSocket || replacementSocket === firstSocket) {
      throw new Error("Expected a replacement websocket instance");
    }

    act(() => {
      replacementSocket.emitOpen();
    });

    expect(replacementSocket.sent).toHaveLength(1);
    expect(JSON.parse(replacementSocket.sent[0])).toMatchObject({
      type: "chat_message",
      content: "Hello queued",
      chapter_id: "chapter-1",
      current_chapter_text: "Chapter body",
    });
  });
});
