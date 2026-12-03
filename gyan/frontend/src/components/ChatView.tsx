import { AlertTriangle, X } from "lucide-react";
import { useEffect, useRef } from "react";
import type { Meta } from "../api/types";
import { useChat } from "../lib/useChat";
import { Composer } from "./Composer";
import { MessageItem } from "./MessageItem";
import { ProviderBadge } from "./ProviderBadge";

interface Props {
  conversationId: string | null;
  meta: Meta | null;
  onChanged: () => void;
  /** Called from the empty state: create a conversation, then send the first message. */
  onStartConversation: (firstMessage: string) => Promise<boolean>;
  pendingFirstMessage: string | null;
  clearPendingFirstMessage: () => void;
}

export function ChatView({ conversationId, meta, onChanged, onStartConversation, pendingFirstMessage, clearPendingFirstMessage }: Props) {
  const chat = useChat(conversationId, onChanged);
  const bottomRef = useRef<HTMLDivElement>(null);
  const maxChars = meta?.max_message_chars ?? 32000;

  // A brand-new conversation created from the landing input: send its first message
  // once the (empty) conversation has loaded.
  useEffect(() => {
    if (pendingFirstMessage && chat.detail && !chat.busy && chat.detail.messages.length === 0) {
      const text = pendingFirstMessage;
      clearPendingFirstMessage();
      void chat.send(text);
    }
  }, [pendingFirstMessage, chat.detail, chat.busy, chat, clearPendingFirstMessage]);

  const lastLen = chat.detail?.messages.at(-1)?.content.length ?? 0;
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end" });
  }, [chat.detail?.messages.length, lastLen]);

  if (!conversationId) {
    return (
      <section className="flex h-full flex-col items-center justify-center px-6">
        <div className="w-full max-w-2xl">
          <h1 className="text-3xl font-semibold tracking-tight">
            What should we <span className="text-violet-accent">investigate</span>?
          </h1>
          <p className="mt-2 text-sm text-ink-300">
            GYAN is being built to attach inspectable evidence to its answers. This is Phase 1: answers come
            straight from the model, with no sources or tools, and are labelled <em>not independently checked</em>.
          </p>
          <div className="mt-6">
            <Composer
              busy={false}
              maxChars={maxChars}
              autoFocus
              placeholder="Start a new conversation…"
              onSend={onStartConversation}
              onStop={() => {}}
            />
          </div>
          {meta && (
            <div className="mt-4">
              <ProviderBadge meta={meta} />
            </div>
          )}
        </div>
      </section>
    );
  }

  const msgs = chat.detail?.messages ?? [];
  const lastAssistant = [...msgs].reverse().find((m) => m.role === "assistant");
  const lastIsUserWithoutReply = msgs.at(-1)?.role === "user" && !chat.busy;

  return (
    <section className="flex h-full min-h-0 flex-col">
      <header className="flex items-center justify-between gap-4 border-b border-ink-800 px-6 py-3">
        <h1 className="truncate text-sm font-medium text-ink-100">{chat.detail?.title ?? "…"}</h1>
        {meta && <ProviderBadge meta={meta} compact />}
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto" aria-live="polite" aria-busy={chat.busy}>
        <div className="mx-auto flex max-w-4xl flex-col gap-5 px-6 py-6">
          {chat.loading && <p className="text-sm text-ink-400">Loading conversation…</p>}
          {!chat.loading && msgs.length === 0 && !chat.busy && (
            <p className="text-sm text-ink-400">No messages yet. Ask something below.</p>
          )}
          {msgs.map((m) => (
            <MessageItem
              key={m.id}
              message={m}
              live={m.id === chat.liveId}
              canEdit={!chat.busy && !m.id.startsWith("pending-")}
              canRegenerate={!chat.busy && m.id === lastAssistant?.id && m === msgs.at(-1)}
              onRegenerate={() => void chat.regenerate()}
              onEdit={(content) => chat.edit(m.id, content)}
            />
          ))}
          {lastIsUserWithoutReply && (
            <div className="flex justify-start">
              <button
                type="button"
                onClick={() => void chat.regenerate()}
                className="rounded-md border border-ink-600 px-3 py-1.5 text-sm text-ink-300 hover:bg-ink-800"
              >
                Generate a reply
              </button>
            </div>
          )}
          <div ref={bottomRef} />
        </div>
      </div>

      <div className="mx-auto w-full max-w-4xl px-6 pb-5">
        {chat.error && (
          <div role="alert" className="mb-2 flex items-start gap-2 rounded-lg border border-bad/40 bg-bad/10 px-3 py-2 text-sm text-bad">
            <AlertTriangle size={16} className="mt-0.5 shrink-0" />
            <span className="flex-1">{chat.error}</span>
            <button type="button" aria-label="Dismiss error" onClick={chat.dismissError}>
              <X size={16} />
            </button>
          </div>
        )}
        <Composer busy={chat.busy} maxChars={maxChars} onSend={chat.send} onStop={() => void chat.stop()} autoFocus />
      </div>
    </section>
  );
}
