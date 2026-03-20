import { useRef, useState, useEffect } from "react";
import { Button, Input, Tag, message } from "antd";
import { SendOutlined, ApiOutlined, DisconnectOutlined } from "@ant-design/icons";
import type { LocalChatMessage } from "../../stores/chatStore";
import type { ChatConnectionState } from "../../types";

interface Props {
  onSend: (content: string) => boolean;
  onApply?: (content: string) => void;
  messages: LocalChatMessage[];
  isStreaming: boolean;
  connected?: boolean;
  connectionState: ChatConnectionState;
  activeUrl?: string;
  lastError?: string | null;
}

export default function ChatPanel({
  onSend,
  onApply,
  messages,
  isStreaming,
  connected = false,
  connectionState,
  activeUrl,
  lastError,
}: Props) {
  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = () => {
    const text = input.trim();
    if (!text || isStreaming) return;
    if (!connected) {
      message.warning(
        `Chat ${connectionState}${activeUrl ? ` (${activeUrl})` : ""}${
          lastError ? `: ${lastError}` : ""
        }`
      );
      return;
    }
    const sent = onSend(text);
    if (!sent) {
      const viaUrl = activeUrl ? ` via ${activeUrl}` : "";
      const errorDetail = lastError ? `: ${lastError}` : "";
      message.warning(`Failed to send chat message${viaUrl}${errorDetail}`);
      return;
    }
    setInput("");
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div
        style={{
          padding: "8px 12px",
          borderBottom: "1px solid #f0f0f0",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <span style={{ fontWeight: "bold" }}>Assistant Chat</span>
        <Tag
          icon={connected ? <ApiOutlined /> : <DisconnectOutlined />}
          color={
            connectionState === "connected"
              ? "success"
              : connectionState === "error"
              ? "default"
              : "processing"
          }
          style={{ margin: 0 }}
        >
          {connectionState === "connected"
            ? "Connected"
            : connectionState === "connecting"
            ? "Connecting"
            : connectionState === "retrying"
            ? "Reconnecting"
            : "Connection failed"}
        </Tag>
      </div>

      <div style={{ flex: 1, overflow: "auto", padding: 12 }}>
        {messages.length === 0 && (
          <div style={{ textAlign: "center", color: "#999", paddingTop: 40, fontSize: 13 }}>
            Describe what you want to write. The assistant will generate text using project context.
          </div>
        )}
        {messages.map((msg) => (
          <div
            key={msg.id}
            style={{
              marginBottom: 12,
              textAlign: msg.role === "user" ? "right" : "left",
            }}
          >
            <div
              style={{
                display: "inline-block",
                maxWidth: "85%",
                padding: "8px 12px",
                borderRadius: 8,
                background: msg.role === "user" ? "#1677ff" : "#f5f5f5",
                color: msg.role === "user" ? "#fff" : "#333",
                fontSize: 14,
                whiteSpace: "pre-wrap",
                textAlign: "left",
                wordBreak: "break-word",
              }}
            >
              {msg.content}
              {msg.isStreaming && <span className="cursor-blink">|</span>}
            </div>
            {msg.role === "assistant" && !msg.isStreaming && msg.content && onApply && (
              <div style={{ marginTop: 4 }}>
                <Button size="small" type="link" onClick={() => onApply(msg.content)}>
                  Apply to Editor
                </Button>
              </div>
            )}
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      <div style={{ padding: 12, borderTop: "1px solid #f0f0f0", display: "flex", gap: 8 }}>
        <Input.TextArea
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder={
            connectionState === "connected" ? "Describe your request..." : "Waiting for connection..."
          }
          autoSize={{ minRows: 1, maxRows: 4 }}
          disabled={connectionState !== "connected"}
          onPressEnter={(event) => {
            if (!event.shiftKey) {
              event.preventDefault();
              handleSend();
            }
          }}
        />
        <Button
          type="primary"
          icon={<SendOutlined />}
          onClick={handleSend}
          loading={isStreaming}
          disabled={connectionState !== "connected"}
        />
      </div>
    </div>
  );
}
