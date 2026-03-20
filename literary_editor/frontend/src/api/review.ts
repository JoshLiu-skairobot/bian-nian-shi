import { api } from "./client";
import type { EditorReview } from "../stores/reviewStore";

interface ReviewRecordApi {
  id: string;
  chapter_id: string;
  summary: string;
  issues: string | unknown[];
  extracted_claims?: string | unknown[];
  created_at: string;
  writeback_confirmed_at?: string | null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function asString(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : fallback;
}

function asNumberArray(value: unknown): number[] {
  if (!Array.isArray(value)) return [];
  return value
    .map((n) => Number(n))
    .filter((n) => Number.isFinite(n));
}

function parseJsonArray<T>(value: string | unknown[] | undefined): T[] {
  if (!value) return [];
  if (Array.isArray(value)) return value as T[];
  try {
    const parsed = JSON.parse(value);
    return Array.isArray(parsed) ? (parsed as T[]) : [];
  } catch {
    return [];
  }
}

function toEditorReview(record: ReviewRecordApi): EditorReview {
  return {
    id: record.id,
    chapter_id: record.chapter_id,
    summary: record.summary ?? "",
    issues: parseJsonArray<unknown>(record.issues).map((issue, index) => {
      const item = isRecord(issue) ? issue : {};
      const severity = item.severity;
      return {
        id: asString(item.id, `${record.id}-issue-${index}`),
        type: asString(item.type, "unknown"),
        severity:
          severity === "error" || severity === "warning" || severity === "info"
            ? severity
            : "info",
        claim_text: asString(item.claim_text),
        text_position: asNumberArray(item.text_position),
        conflicting_fact: asString(item.conflicting_fact),
        source: asString(item.source),
        explanation: asString(item.explanation),
        suggestion: asString(item.suggestion),
      };
    }),
    extracted_claims: parseJsonArray<unknown>(record.extracted_claims).map((claim, index) => {
      const item = isRecord(claim) ? claim : {};
      return {
        id: asString(item.id, `${record.id}-claim-${index}`),
        category: asString(item.category, asString(item.type, "general")),
        claim: asString(item.claim, asString(item.claim_text)),
        text_position: asNumberArray(item.text_position),
        confidence: typeof item.confidence === "number" ? item.confidence : undefined,
      };
    }),
    created_at: record.created_at,
    writeback_confirmed_at: record.writeback_confirmed_at ?? null,
  };
}

export const reviewApi = {
  async list(projectId: string, chapterId: string): Promise<EditorReview[]> {
    const data = await api.get<ReviewRecordApi[]>(
      `/projects/${projectId}/chapters/${chapterId}/reviews`
    );
    return data.map(toEditorReview);
  },
  async latest(projectId: string, chapterId: string): Promise<EditorReview | null> {
    try {
      const data = await api.get<ReviewRecordApi>(
        `/projects/${projectId}/chapters/${chapterId}/reviews/latest`
      );
      return toEditorReview(data);
    } catch {
      return null;
    }
  },
  async confirmWriteback(projectId: string, chapterId: string, reviewId: string) {
    return api.post<{ confirmed_at?: string; writeback_confirmed_at?: string }>(
      `/projects/${projectId}/chapters/${chapterId}/reviews/${reviewId}/confirm-writeback`,
      {}
    );
  },
};
