import { SSEParser } from "./sse";
import type {
  Conversation,
  ConversationDetail,
  Meta,
  Project,
  SearchHit,
  StreamEvent,
  User,
} from "./types";

/** Error carrying the backend's stable machine code (see backend/app/errors.py). */
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}

// Required on every unsafe request; the backend rejects POST/PATCH/DELETE without it (CSRF).
const CLIENT_HEADER = { "X-Aether-Client": "web" };

async function toApiError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    if (body?.error?.code) return new ApiError(res.status, body.error.code, body.error.message);
  } catch {
    /* fall through */
  }
  return new ApiError(res.status, "http_error", `Request failed (HTTP ${res.status})`);
}

async function request<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      method: init.method ?? "GET",
      credentials: "same-origin",
      headers: { ...CLIENT_HEADER, ...(init.body !== undefined ? { "Content-Type": "application/json" } : {}) },
      body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
    });
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the GYAN server. Is the backend running?");
  }
  if (!res.ok) throw await toApiError(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  me: () => request<User>("/api/auth/me"),
  register: (email: string, password: string) =>
    request<User>("/api/auth/register", { method: "POST", body: { email, password } }),
  login: (email: string, password: string) =>
    request<User>("/api/auth/login", { method: "POST", body: { email, password } }),
  logout: () => request<void>("/api/auth/logout", { method: "POST" }),
  deleteAccount: (password: string) => request<void>("/api/auth/me", { method: "DELETE", body: { password } }),

  meta: () => request<Meta>("/api/meta"),
  projects: () => request<Project[]>("/api/projects"),
  createProject: (name: string) => request<Project>("/api/projects", { method: "POST", body: { name } }),

  conversations: (projectId: string) =>
    request<Conversation[]>(`/api/conversations?project_id=${encodeURIComponent(projectId)}`),
  createConversation: (projectId: string) =>
    request<Conversation>("/api/conversations", { method: "POST", body: { project_id: projectId } }),
  conversation: (id: string) => request<ConversationDetail>(`/api/conversations/${id}`),
  renameConversation: (id: string, title: string) =>
    request<Conversation>(`/api/conversations/${id}`, { method: "PATCH", body: { title } }),
  deleteConversation: (id: string) => request<void>(`/api/conversations/${id}`, { method: "DELETE" }),
  search: (q: string) => request<SearchHit[]>(`/api/conversations/search?q=${encodeURIComponent(q)}`),

  editMessage: (id: string, content: string) =>
    request<ConversationDetail>(`/api/messages/${id}`, { method: "PATCH", body: { content } }),
  cancelMessage: (id: string) => request<void>(`/api/messages/${id}/cancel`, { method: "POST" }),
};

/**
 * POST to a streaming endpoint and deliver parsed events to `onEvent`.
 * Resolves when the stream ends. Pre-stream failures (404/409/429/422) reject with ApiError.
 */
export async function streamRequest(
  path: string,
  body: unknown | undefined,
  onEvent: (e: StreamEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  let res: Response;
  try {
    res = await fetch(path, {
      method: "POST",
      credentials: "same-origin",
      headers: { ...CLIENT_HEADER, Accept: "text/event-stream", ...(body !== undefined ? { "Content-Type": "application/json" } : {}) },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch (e) {
    if ((e as Error).name === "AbortError") return;
    throw new ApiError(0, "network_error", "Cannot reach the GYAN server.");
  }
  if (!res.ok || !res.body) throw await toApiError(res);

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  const parser = new SSEParser();
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      for (const raw of parser.feed(value)) {
        onEvent({ event: raw.event, data: JSON.parse(raw.data) } as StreamEvent);
      }
    }
  } catch (e) {
    if ((e as Error).name !== "AbortError") throw new ApiError(0, "stream_interrupted", "The connection dropped mid-reply.");
  }
}

export function newClientMessageId(): string {
  return crypto.randomUUID().replace(/-/g, "");
}
