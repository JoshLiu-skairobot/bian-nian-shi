import { useCallback, useEffect, useRef, useState } from "react";
import type { EditorReview, ReviewIssue, ExtractedClaim } from "../stores/reviewStore";
import { getWsBaseCandidates } from "../api/base";

function getReviewWebSocketUrls(projectId: string, chapterId: string): string[] {
  return getWsBaseCandidates().map((base) => `${base}/review/${projectId}/${chapterId}`);
}

interface ReviewStartedEvent {
  type: "review_started";
  review_id?: string;
}

interface ReviewStageEvent {
  type: "review_stage";
  stage?: string;
  message?: string;
}

interface ReviewResultEvent {
  type: "review_result";
  review?: Partial<EditorReview>;
  summary?: string;
  issues?: ReviewIssue[];
  extracted_claims?: ExtractedClaim[];
}

interface ReviewCompleteEvent {
  type: "review_complete";
  review?: Partial<EditorReview>;
  review_id?: string;
}

interface ReviewErrorEvent {
  type: "review_error";
  error?: string;
  message?: string;
}

type ReviewSocketEvent =
  | ReviewStartedEvent
  | ReviewStageEvent
  | ReviewResultEvent
  | ReviewCompleteEvent
  | ReviewErrorEvent;

interface UseReviewWebSocketOptions {
  projectId?: string;
  chapterId?: string;
  onStarted?: (reviewId?: string) => void;
  onStage?: (stage: string, message: string) => void;
  onResult?: (partial: Partial<EditorReview>) => void;
  onComplete?: (partial: Partial<EditorReview>, reviewId?: string) => void;
  onError?: (message: string) => void;
}

function safeParseEvent(raw: string): ReviewSocketEvent | null {
  try {
    const data = JSON.parse(raw) as ReviewSocketEvent;
    if (!data || typeof data !== "object" || typeof data.type !== "string") {
      return null;
    }
    return data;
  } catch {
    return null;
  }
}

export function useReviewWebSocket({
  projectId,
  chapterId,
  onStarted,
  onStage,
  onResult,
  onComplete,
  onError,
}: UseReviewWebSocketOptions) {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const candidateIndexRef = useRef(0);
  const [connected, setConnected] = useState(false);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    if (!projectId || !chapterId) return;
    let disposed = false;

    const connect = () => {
      const urls = getReviewWebSocketUrls(projectId, chapterId);
      const candidateIndex = Math.min(candidateIndexRef.current, urls.length - 1);
      const url = urls[candidateIndex];
      let opened = false;
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        opened = true;
        setConnected(true);
      };

      ws.onmessage = (event) => {
        const msg = safeParseEvent(event.data);
        if (!msg) return;

        switch (msg.type) {
          case "review_started":
            setRunning(true);
            onStarted?.(msg.review_id);
            break;
          case "review_stage":
            onStage?.(msg.stage ?? "running", msg.message ?? "");
            break;
          case "review_result":
            onResult?.({
              ...(msg.review ?? {}),
              summary: msg.summary ?? msg.review?.summary ?? "",
              issues: msg.issues ?? msg.review?.issues ?? [],
              extracted_claims:
                msg.extracted_claims ?? msg.review?.extracted_claims ?? [],
            });
            break;
          case "review_complete":
            setRunning(false);
            onComplete?.(msg.review ?? {}, msg.review_id);
            break;
          case "review_error":
            setRunning(false);
            onError?.(msg.error ?? msg.message ?? "Review failed");
            break;
        }
      };

      ws.onclose = () => {
        setConnected(false);
        wsRef.current = null;
        if (disposed) {
          return;
        }
        if (reconnectTimerRef.current) {
          window.clearTimeout(reconnectTimerRef.current);
        }
        const hasNextCandidate = !opened && candidateIndexRef.current < urls.length - 1;
        if (hasNextCandidate) {
          candidateIndexRef.current += 1;
          reconnectTimerRef.current = window.setTimeout(connect, 250);
          return;
        }
        candidateIndexRef.current = 0;
        reconnectTimerRef.current = window.setTimeout(connect, 2000);
      };

      ws.onerror = () => ws.close();
    };

    connect();

    return () => {
      disposed = true;
      if (reconnectTimerRef.current) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      wsRef.current?.close();
      wsRef.current = null;
      candidateIndexRef.current = 0;
      setConnected(false);
      setRunning(false);
    };
  }, [chapterId, projectId, onComplete, onError, onResult, onStage, onStarted]);

  const startReview = useCallback(
    (chapterText: string) => {
      const ws = wsRef.current;
      if (!ws || ws.readyState !== WebSocket.OPEN || !chapterId) return false;
      ws.send(
        JSON.stringify({
          type: "review_start",
          chapter_id: chapterId,
          chapter_text: chapterText,
        })
      );
      return true;
    },
    [chapterId]
  );

  return { connected, running, startReview };
}
