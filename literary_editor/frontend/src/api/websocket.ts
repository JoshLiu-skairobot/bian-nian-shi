import { getWsBaseCandidates } from "./base";

export function getChatWebSocketUrls(projectId: string): string[] {
  return getWsBaseCandidates().map((base) => `${base}/chat/${projectId}`);
}
