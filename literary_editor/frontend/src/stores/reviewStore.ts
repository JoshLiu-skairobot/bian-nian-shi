import { create } from "zustand";

export type ReviewSeverity = "error" | "warning" | "info";

export interface ReviewIssue {
  id: string;
  type: string;
  severity: ReviewSeverity;
  claim_text: string;
  text_position: number[];
  conflicting_fact: string;
  source: string;
  explanation: string;
  suggestion: string;
}

export interface ExtractedClaim {
  id: string;
  category: string;
  claim: string;
  text_position: number[];
  confidence?: number;
}

export interface EditorReview {
  id: string;
  chapter_id: string;
  summary: string;
  issues: ReviewIssue[];
  extracted_claims: ExtractedClaim[];
  created_at: string;
  writeback_confirmed_at?: string | null;
}

interface ReviewStore {
  history: EditorReview[];
  selectedReviewId: string | null;
  isReviewing: boolean;
  stage: string;
  lastError: string;
  stageMessages: string[];
  focusedIssueId: string | null;
  setHistory: (reviews: EditorReview[]) => void;
  upsertLatest: (review: EditorReview) => void;
  setSelectedReview: (reviewId: string | null) => void;
  setReviewing: (value: boolean) => void;
  setStage: (value: string) => void;
  pushStageMessage: (value: string) => void;
  resetStageMessages: () => void;
  setLastError: (value: string) => void;
  setFocusedIssue: (issueId: string | null) => void;
  markWritebackConfirmed: (reviewId: string, when: string) => void;
}

function sortByCreatedAtDesc(reviews: EditorReview[]) {
  return [...reviews].sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
  );
}

export const useReviewStore = create<ReviewStore>((set, get) => ({
  history: [],
  selectedReviewId: null,
  isReviewing: false,
  stage: "",
  lastError: "",
  stageMessages: [],
  focusedIssueId: null,
  setHistory: (reviews) =>
    set({
      history: sortByCreatedAtDesc(reviews),
      selectedReviewId: reviews.length > 0 ? reviews[0].id : null,
    }),
  upsertLatest: (review) =>
    set((state) => {
      const existing = state.history.filter((r) => r.id !== review.id);
      const history = sortByCreatedAtDesc([review, ...existing]);
      return {
        history,
        selectedReviewId: review.id,
      };
    }),
  setSelectedReview: (reviewId) => set({ selectedReviewId: reviewId }),
  setReviewing: (value) => set({ isReviewing: value }),
  setStage: (value) => set({ stage: value }),
  pushStageMessage: (value) =>
    set((state) => {
      const next = [...state.stageMessages, value];
      return { stageMessages: next.slice(-8) };
    }),
  resetStageMessages: () => set({ stageMessages: [] }),
  setLastError: (value) => set({ lastError: value }),
  setFocusedIssue: (issueId) => {
    if (get().focusedIssueId === issueId) return;
    set({ focusedIssueId: issueId });
  },
  markWritebackConfirmed: (reviewId, when) =>
    set((state) => ({
      history: state.history.map((r) =>
        r.id === reviewId ? { ...r, writeback_confirmed_at: when } : r
      ),
    })),
}));

