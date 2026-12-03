import { ArrowUp, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";

interface Props {
  busy: boolean;
  maxChars: number;
  onSend: (text: string) => Promise<boolean>;
  onStop: () => void;
  placeholder?: string;
  autoFocus?: boolean;
}

/** Message input: Enter sends, Shift+Enter inserts a newline, Stop cancels a live reply. */
export function Composer({ busy, maxChars, onSend, onStop, placeholder, autoFocus }: Props) {
  const [text, setText] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);
  const over = text.length > maxChars;

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 240)}px`;
  }, [text]);

  useEffect(() => {
    if (autoFocus) ref.current?.focus();
  }, [autoFocus]);

  async function submit() {
    const value = text.trim();
    if (!value || busy || over) return;
    // Clear only once the server accepted the turn, so a rejected send keeps the draft.
    if (await onSend(value)) setText("");
  }

  return (
    <form
      className="rounded-2xl border border-ink-700 bg-ink-900 p-2 shadow-lg shadow-black/30 focus-within:border-violet-accent/60"
      onSubmit={(e) => {
        e.preventDefault();
        void submit();
      }}
    >
      <label htmlFor="composer" className="sr-only">
        Message
      </label>
      <div className="flex items-end gap-2">
        <textarea
          id="composer"
          ref={ref}
          rows={1}
          value={text}
          placeholder={placeholder ?? "Ask GYAN…"}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              void submit();
            }
          }}
          className="max-h-60 flex-1 resize-none bg-transparent px-2 py-2 text-[0.95rem] text-ink-100 placeholder:text-ink-400 focus:outline-none"
        />
        {busy ? (
          <button
            type="button"
            onClick={onStop}
            aria-label="Stop generating"
            title="Stop generating"
            className="grid size-9 place-items-center rounded-xl bg-ink-700 text-ink-100 transition hover:bg-ink-600"
          >
            <Square size={14} fill="currentColor" />
          </button>
        ) : (
          <button
            type="submit"
            aria-label="Send message"
            title="Send (Enter)"
            disabled={!text.trim() || over}
            className="grid size-9 place-items-center rounded-xl bg-violet-deep text-white transition hover:bg-violet-accent disabled:cursor-not-allowed disabled:bg-ink-700 disabled:text-ink-400"
          >
            <ArrowUp size={18} />
          </button>
        )}
      </div>
      <div className="flex justify-between px-2 pt-1 text-[11px] text-ink-400">
        <span>Enter to send · Shift+Enter for a new line</span>
        {text.length > maxChars * 0.8 && (
          <span className={over ? "text-bad" : undefined} aria-live="polite">
            {text.length.toLocaleString()} / {maxChars.toLocaleString()}
          </span>
        )}
      </div>
    </form>
  );
}
