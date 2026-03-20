import { create } from "zustand";
import type { Chapter, ReviewIssue } from "../types";

interface EditorStore {
  currentChapter: Chapter | null;
  isDirty: boolean;
  annotations: ReviewIssue[];
  setCurrentChapter: (c: Chapter | null) => void;
  setDirty: (dirty: boolean) => void;
  setAnnotations: (a: ReviewIssue[]) => void;
}

export const useEditorStore = create<EditorStore>((set) => ({
  currentChapter: null,
  isDirty: false,
  annotations: [],
  setCurrentChapter: (c) => set({ currentChapter: c, isDirty: false }),
  setDirty: (dirty) => set({ isDirty: dirty }),
  setAnnotations: (a) => set({ annotations: a }),
}));
