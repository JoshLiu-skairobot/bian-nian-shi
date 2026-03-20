// @vitest-environment jsdom
import { fireEvent, render } from "@testing-library/react";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { message } from "antd";
import ChatPanel from "./ChatPanel";

class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}

beforeAll(() => {
  globalThis.ResizeObserver = ResizeObserverMock as unknown as typeof ResizeObserver;
  Element.prototype.scrollIntoView = () => undefined;
});

describe("ChatPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows a detailed warning when sendMessage fails", () => {
    const warnSpy = vi
      .spyOn(message, "warning")
      .mockReturnValue({} as ReturnType<typeof message.warning>);
    const sendSpy = vi.fn(() => false);

    const { getByPlaceholderText, container } = render(
      <ChatPanel
        onSend={sendSpy}
        messages={[]}
        isStreaming={false}
        connectionState="connected"
        activeUrl="ws://backend-chat"
        lastError="timeout"
        connected
      />
    );

    const textarea = getByPlaceholderText("Describe your request...") as HTMLTextAreaElement;
    fireEvent.change(textarea, { target: { value: "Hello" } });
    const button = container.querySelector("button");
    if (!button) {
      throw new Error("Send button not found");
    }

    fireEvent.click(button);

    expect(sendSpy).toHaveBeenCalledWith("Hello");
    expect(warnSpy).toHaveBeenCalledWith(
      "Failed to send chat message via ws://backend-chat: timeout"
    );
  });
});
