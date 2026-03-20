import { api } from "./client";
import type { Chapter, ChapterCreate, ChapterUpdate } from "../types";

export const chaptersApi = {
  list: (projectId: string) =>
    api.get<Chapter[]>(`/projects/${projectId}/chapters`),
  get: (projectId: string, chapterId: string) =>
    api.get<Chapter>(`/projects/${projectId}/chapters/${chapterId}`),
  create: (projectId: string, data: ChapterCreate) =>
    api.post<Chapter>(`/projects/${projectId}/chapters`, data),
  update: (projectId: string, chapterId: string, data: ChapterUpdate) =>
    api.put<Chapter>(`/projects/${projectId}/chapters/${chapterId}`, data),
  delete: (projectId: string, chapterId: string) =>
    api.delete(`/projects/${projectId}/chapters/${chapterId}`),
  reorder: (projectId: string, chapterIds: string[]) =>
    api.put<Chapter[]>(`/projects/${projectId}/chapters`, { chapter_ids: chapterIds }),
};
