import { Check, Copy, Pencil, RotateCcw, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Message } from "../api/types";
import { Markdown } from "./Markdown";

interface Props {
  message: Message;
  /** True while this assistant message is receiving deltas. */
  live?: boolean;
  /** Offer "Regenerate" (only on the last assistant message, when idle). */
  canRegenerate?: boolean;
  /** Offer "Edit" (user messages, when idle). */
  canEdit?: boolean;
  onRegenerate?: () => void;
  onEdit?: (content: string) => Promise<void>;
}

function StatusNote({ m }: { m: Message }) {
  if (m.status === "cancelled")
    return <Note tone="warn">Stopped by you. The text above is partial.</Note>;
  if (m.status === "error")
    return (
      <Note tone="bad">
        Reply failed{m.error_code ? ` (${m.error_code})` : ""}: {m.error_message ?? "unknown error"}
        {m.content ? " The text above is partial." : ""}
      </Note>
    );
  if (m.stop_reason === "max_tokens")
    return <Note tone="warn">The reply hit the output length limit and is truncated.</Note>;
  if (m.stop_reason === "refusal") return <Note tone="warn">The model declined this request.</Note>;
  return null;
}

function Note({ tone, children }: { tone: "warn" | "bad"; children: React.ReactNode }) {
  const cls = tone === "bad" ? "border-bad/40 text-bad" : "border-warn/40 text-warn";
  return (
    <p role="status" className={`mt-3 rounded-md border px-3 py-2 text-xs ${cls}`}>
      {children}
    </p>
  );
}

function IconButton(props: { label: string; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      aria-label={props.label}
      title={props.label}
      onClick={props.onClick}
      className="rounded-md p-1.5 text-ink-400 transition hover:bg-ink-800 hover:text-ink-100"
    >
      {props.children}
    </button>
  );
}

export function MessageItem({ message: m, live, canRegenerate, canEdit, onRegenerate, onEdit }: Props) {
  const [copied, setCopied] = useState(false);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(m.content);
  const [saving, setSaving] = useState(false);
  const [copyError, setCopyError] = useState(false);
  const editRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (editing) editRef.current?.focus();
  }, [editing]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(m.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopyError(true);
      setTimeout(() => setCopyError(false), 2500);
    }
  }

  async function saveEdit() {
    if (!onEdit || !draft.trim()) return;
    setSaving(true);
    try {
      await onEdit(draft);
      setEditing(false);
    } finally {
      setSaving(false);
    }
  }

  const isUser = m.role === "user";
  return (
    <article
      aria-label={isUser ? "Your message" : "GYAN reply"}
      className={`group fade-in flex ${isUser ? "justify-end" : "justify-start"}`}
    >
      <div
        className={
          isUser
            ? "max-w-[85%] rounded-2xl rounded-br-md bg-ink-800 px-4 py-3"
            : "w-full max-w-[85ch] rounded-2xl border border-ink-700/70 bg-ink-900 px-5 py-4"
        }
      >
        {!isUser && (
          <div className="mb-2 flex items-center gap-2 text-[11px] uppercase tracking-wider text-ink-400">
            <span className="font-semibold text-violet-accent">GYAN</span>
            {m.model && <span className="font-mono normal-case tracking-normal">{m.model}</span>}
            {/* Phase 1 honesty marker: nothing in this reply was checked by a tool. */}
            {m.status === "complete" && (
              <span
                className="rounded border border-ink-600 px-1.5 py-px normal-case tracking-normal"
                title="No sources were retrieved and no tools ran for this answer (Phase 1)."
              >
                not independently checked
              </span>
            )}
          </div>
        )}

        {editing ? (
          <div>
            <label className="sr-only" htmlFor={`edit-${m.id}`}>
              Edit message
            </label>
            <textarea
              id={`edit-${m.id}`}
              ref={editRef}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              rows={Math.min(12, Math.max(3, draft.split("\n").length))}
              className="w-full min-w-[min(60ch,70vw)] resize-y rounded-lg border border-ink-600 bg-ink-950 p-2 text-sm"
            />
            <p className="mt-1 text-xs text-ink-400">Saving replaces this message and the replies after it.</p>
            <div className="mt-2 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => {
                  setEditing(false);
                  setDraft(m.content);
                }}
                className="rounded-md px-3 py-1.5 text-sm text-ink-300 hover:bg-ink-700"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={saving || !draft.trim()}
                onClick={saveEdit}
                className="rounded-md bg-violet-deep px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50"
              >
                {saving ? "Saving…" : "Save & regenerate"}
              </button>
            </div>
          </div>
        ) : isUser ? (
          <p className="whitespace-pre-wrap break-words text-[0.95rem] leading-relaxed">{m.content}</p>
        ) : m.content ? (
          <div className={live ? "caret" : undefined}>
            <Markdown text={m.content} />
          </div>
        ) : live ? (
          <p className="text-sm text-ink-400">
            <span className="caret">Thinking</span>
          </p>
        ) : null}

        {!live && <StatusNote m={m} />}
        {m.edited_at && !editing && <p className="mt-1 text-[11px] text-ink-400">edited</p>}

        {!live && !editing && (
          <div
            className={`mt-2 flex gap-1 opacity-60 transition group-hover:opacity-100 group-focus-within:opacity-100 ${isUser ? "justify-end" : ""}`}
          >
            {m.content && (
              <IconButton label={copied ? "Copied" : copyError ? "Copy failed" : "Copy message"} onClick={copy}>
                {copied ? <Check size={15} /> : copyError ? <X size={15} /> : <Copy size={15} />}
              </IconButton>
            )}
            {isUser && canEdit && onEdit && (
              <IconButton label="Edit message" onClick={() => setEditing(true)}>
                <Pencil size={15} />
              </IconButton>
            )}
            {!isUser && canRegenerate && onRegenerate && (
              <IconButton label="Regenerate reply" onClick={onRegenerate}>
                <RotateCcw size={15} />
              </IconButton>
            )}
          </div>
        )}
      </div>
    </article>
  );
}
