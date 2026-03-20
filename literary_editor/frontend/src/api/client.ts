import { getApiBaseCandidates } from "./base";

function isFetchConnectivityError(error: unknown): boolean {
  return error instanceof TypeError;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const candidates = getApiBaseCandidates();
  let lastError: unknown = null;

  for (const base of candidates) {
    try {
      const res = await fetch(`${base}${path}`, {
        headers: { "Content-Type": "application/json" },
        ...options,
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail || res.statusText);
      }
      if (res.status === 204) return undefined as T;
      return res.json();
    } catch (error) {
      lastError = error;
      if (!isFetchConnectivityError(error)) {
        throw error;
      }
    }
  }

  const details = lastError instanceof Error ? lastError.message : "Unknown error";
  throw new Error(`Failed to reach backend. Tried: ${candidates.join(", ")}. ${details}`);
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body: unknown) =>
    request<T>(path, { method: "POST", body: JSON.stringify(body) }),
  put: <T>(path: string, body: unknown) =>
    request<T>(path, { method: "PUT", body: JSON.stringify(body) }),
  delete: (path: string) =>
    request<void>(path, { method: "DELETE" }),
};
