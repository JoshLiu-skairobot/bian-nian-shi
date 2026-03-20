import { Button, Empty, List, Tag, Typography, Tooltip } from "antd";
import { CheckCircleOutlined, SyncOutlined } from "@ant-design/icons";
import type { EditorReview, ReviewIssue } from "../../stores/reviewStore";

const severityColor: Record<string, string> = {
  error: "red",
  warning: "gold",
  info: "blue",
};

interface Props {
  chapterSelected: boolean;
  connected: boolean;
  isReviewing: boolean;
  stage: string;
  stageMessages: string[];
  lastError: string;
  currentReview: EditorReview | null;
  history: EditorReview[];
  focusedIssueId: string | null;
  onStartReview: () => void;
  onIssueHover: (issueId: string | null) => void;
  onIssueFocus: (issueId: string | null) => void;
  onSelectReview: (reviewId: string) => void;
  onConfirmWriteback: () => void;
}

function formatTime(value: string) {
  const dt = new Date(value);
  if (Number.isNaN(dt.getTime())) return value;
  return `${dt.toLocaleDateString()} ${dt.toLocaleTimeString()}`;
}

function ReviewIssueItem({
  issue,
  active,
  onHover,
  onFocus,
}: {
  issue: ReviewIssue;
  active: boolean;
  onHover: (issueId: string | null) => void;
  onFocus: (issueId: string | null) => void;
}) {
  return (
    <List.Item
      style={{
        borderRadius: 8,
        padding: "10px 12px",
        border: active ? "1px solid #69b1ff" : "1px solid #f0f0f0",
        background: active ? "#f0f7ff" : "#fff",
        transition: "all .2s ease",
        cursor: "pointer",
      }}
      onMouseEnter={() => onHover(issue.id)}
      onMouseLeave={() => onHover(null)}
      onClick={() => onFocus(issue.id)}
    >
      <div style={{ width: "100%" }}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: 8,
          }}
        >
          <Tag color={severityColor[issue.severity] ?? "default"}>{issue.severity}</Tag>
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            {issue.type}
          </Typography.Text>
        </div>
        <Typography.Paragraph
          ellipsis={{ rows: 2 }}
          style={{ margin: "8px 0 4px", fontSize: 13 }}
        >
          {issue.explanation || issue.claim_text || "No details"}
        </Typography.Paragraph>
        {issue.suggestion && (
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            Suggestion: {issue.suggestion}
          </Typography.Text>
        )}
      </div>
    </List.Item>
  );
}

export default function ReviewPanel({
  chapterSelected,
  connected,
  isReviewing,
  stage,
  stageMessages,
  lastError,
  currentReview,
  history,
  focusedIssueId,
  onStartReview,
  onIssueHover,
  onIssueFocus,
  onSelectReview,
  onConfirmWriteback,
}: Props) {
  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div
        style={{
          padding: "10px 12px",
          borderBottom: "1px solid #f0f0f0",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 8,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <strong>Review</strong>
          <Tag color={connected ? "success" : "default"}>
            {connected ? "connected" : "connecting"}
          </Tag>
          {isReviewing && (
            <Tag icon={<SyncOutlined spin />} color="processing">
              {stage || "running"}
            </Tag>
          )}
        </div>
        <Button
          size="small"
          type="primary"
          disabled={!chapterSelected || !connected || isReviewing}
          onClick={onStartReview}
        >
          Start Review
        </Button>
      </div>

      <div style={{ padding: "10px 12px", borderBottom: "1px solid #f5f5f5" }}>
        {lastError ? (
          <Typography.Text type="danger" style={{ fontSize: 12 }}>
            {lastError}
          </Typography.Text>
        ) : (
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            {isReviewing ? "Review in progress..." : "Run review to detect consistency and style issues."}
          </Typography.Text>
        )}
        {stageMessages.length > 0 && (
          <div style={{ marginTop: 8 }}>
            {stageMessages.map((item, idx) => (
              <div key={`${item}-${idx}`} style={{ fontSize: 12, color: "#666" }}>
                {item}
              </div>
            ))}
          </div>
        )}
      </div>

      <div style={{ flex: 1, overflow: "auto", padding: "10px 12px" }}>
        {!currentReview ? (
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description="No review yet"
            style={{ marginTop: 24 }}
          />
        ) : (
          <>
            <div style={{ marginBottom: 10 }}>
              <Typography.Text strong style={{ fontSize: 13 }}>
                Summary
              </Typography.Text>
              <Typography.Paragraph style={{ margin: "6px 0 0", fontSize: 13 }}>
                {currentReview.summary || "No summary"}
              </Typography.Paragraph>
              <div style={{ display: "flex", justifyContent: "space-between", marginTop: 8 }}>
                <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                  {formatTime(currentReview.created_at)}
                </Typography.Text>
                <Tooltip title="Confirm this review's extracted facts into long-term memory">
                  <Button
                    size="small"
                    icon={currentReview.writeback_confirmed_at ? <CheckCircleOutlined /> : undefined}
                    disabled={Boolean(currentReview.writeback_confirmed_at)}
                    onClick={onConfirmWriteback}
                  >
                    {currentReview.writeback_confirmed_at ? "Confirmed" : "Confirm Writeback"}
                  </Button>
                </Tooltip>
              </div>
            </div>

            <Typography.Text strong style={{ fontSize: 13 }}>
              Issues ({currentReview.issues.length})
            </Typography.Text>
            <List
              style={{ marginTop: 8 }}
              dataSource={currentReview.issues}
              locale={{ emptyText: "No issues found" }}
              renderItem={(issue) => (
                <ReviewIssueItem
                  key={issue.id}
                  issue={issue}
                  active={focusedIssueId === issue.id}
                  onHover={onIssueHover}
                  onFocus={onIssueFocus}
                />
              )}
            />
          </>
        )}
      </div>

      <div style={{ borderTop: "1px solid #f0f0f0", padding: "10px 12px", maxHeight: 150, overflow: "auto" }}>
        <Typography.Text strong style={{ fontSize: 12 }}>
          History
        </Typography.Text>
        <List
          size="small"
          dataSource={history}
          locale={{ emptyText: "No history" }}
          renderItem={(item) => (
            <List.Item
              style={{ cursor: "pointer", padding: "6px 0" }}
              onClick={() => onSelectReview(item.id)}
            >
              <Typography.Text ellipsis style={{ fontSize: 12 }}>
                {formatTime(item.created_at)}
              </Typography.Text>
            </List.Item>
          )}
        />
      </div>
    </div>
  );
}

