import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api, newClientMessageId, streamRequest } from "../api/client";
import type { ConversationDetail, Message, StreamEvent } from "../api/types";

export interface ChatState {
  detail: ConversationDetail | null;
  loading: boolean;
  busy: boolean;
  liveId: string | null;
  error: string | null;
}

/**
 * Owns one conversation's client state and its streaming lifecycle.
 * The server is the source of truth: after every stream ends (done, error, stop, or a
 * dropped connection) the conversation is re-fetched so the UI shows what was persisted.
 */
export function useChat(conversationId: string | null, onChanged: () => void) {
  const [state, setState] = useState<ChatState>({ detail: null, loading: false, busy: false, liveId: null, error: null });
  const abortRef = useRef<AbortController | null>(null);
  const liveIdRef = useRef<string | null>(null);
  const stopTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const reload = useCallback(async (id: string) => {
    try {
      const detail = await api.conversation(id);
      setState((s) => ({ ...s, detail, loading: false }));
    } catch (e) {
      setState((s) => ({ ...s, loading: false, error: (e as ApiError).message }));
    }
  }, []);

  useEffect(() => {
    abortRef.current?.abort();
    setState({ detail: null, loading: !!conversationId, busy: false, liveId: null, error: null });
    if (conversationId) void reload(conversationId);
  }, [conversationId, reload]);

  const patchMessages = (fn: (ms: Message[]) => Message[]) =>
    setState((s) => (s.detail ? { ...s, detail: { ...s.detail, messages: fn(s.detail.messages) } } : s));

  const handleEvent = useCallback((e: StreamEvent) => {
    switch (e.event) {
      case "user_message":
        patchMessages((ms) => [...ms.filter((m) => !m.id.startsWith("pending-")), e.data.message]);
        break;
      case "assistant_started": {
        liveIdRef.current = e.data.message_id;
        const placeholder: Message = {
          id: e.data.message_id, seq: Number.MAX_SAFE_INTEGER, role: "assistant", content: "",
          status: "streaming", model: e.data.model, created_at: new Date().toISOString(),
        };
        patchMessages((ms) => [...ms, placeholder]);
        setState((s) => ({ ...s, liveId: e.data.message_id }));
        break;
      }
      case "delta":
        patchMessages((ms) =>
          ms.map((m) => (m.id === liveIdRef.current ? { ...m, content: m.content + e.data.text } : m)),
        );
        break;
      case "done":
        patchMessages((ms) => ms.map((m) => (m.id === e.data.message.id ? e.data.message : m)));
        break;
      case "error":
        setState((s) => ({ ...s, error: null })); // persisted error is shown on the message itself
        break;
    }
  }, []);

  const run = useCallback(
    async (path: string, body: unknown | undefined, optimistic?: Message): Promise<boolean> => {
      if (!conversationId) return false;
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      liveIdRef.current = null;
      setState((s) => ({ ...s, busy: true, error: null }));
      if (optimistic) patchMessages((ms) => [...ms, optimistic]);
      let accepted = true;
      try {
        await streamRequest(path, body, handleEvent, ctrl.signal);
      } catch (e) {
        const err = e as ApiError;
        accepted = err.code === "stream_interrupted"; // pre-stream rejection: keep the draft
        setState((s) => ({ ...s, error: err.message }));
      } finally {
        abortRef.current = null;
        liveIdRef.current = null;
        setState((s) => ({ ...s, busy: false, liveId: null }));
        if (stopTimer.current) clearTimeout(stopTimer.current);
        await reload(conversationId);
        onChanged();
      }
      return accepted;
    },
    [conversationId, handleEvent, reload, onChanged],
  );

  const send = useCallback(
    (content: string) =>
      run(`/api/conversations/${conversationId}/messages`, { content, client_message_id: newClientMessageId() }, {
        id: `pending-${Date.now()}`, seq: Number.MAX_SAFE_INTEGER - 1, role: "user", content,
        status: "complete", created_at: new Date().toISOString(),
      }),
    [conversationId, run],
  );

  const regenerate = useCallback(
    () => run(`/api/conversations/${conversationId}/regenerate`, undefined),
    [conversationId, run],
  );

  const edit = useCallback(
    async (messageId: string, content: string) => {
      try {
        const detail = await api.editMessage(messageId, content);
        setState((s) => ({ ...s, detail }));
      } catch (e) {
        setState((s) => ({ ...s, error: (e as ApiError).message }));
        throw e;
      }
      await regenerate();
    },
    [regenerate],
  );

  const stop = useCallback(async () => {
    const id = liveIdRef.current;
    const ctrl = abortRef.current;
    if (!ctrl) return;
    // Preferred: ask the server to stop, which ends the stream with a clean `done` event.
    // Fallback: drop the connection; the server persists the partial reply on disconnect.
    if (!id) {
      ctrl.abort();
      return;
    }
    stopTimer.current = setTimeout(() => ctrl.abort(), 3000);
    try {
      await api.cancelMessage(id);
    } catch {
      ctrl.abort();
    }
  }, []);

  return { ...state, send, regenerate, edit, stop, dismissError: () => setState((s) => ({ ...s, error: null })) };
}
