import type { Meta } from "../api/types";

/** Always tells the user what is producing replies — and warns loudly if it isn't an AI model. */
export function ProviderBadge({ meta, compact }: { meta: Meta; compact?: boolean }) {
  if (!meta.is_language_model) {
    return (
      <span
        className="inline-flex items-center gap-1.5 rounded-full border border-warn/50 bg-warn/10 px-2.5 py-1 text-xs text-warn"
        title={meta.provider_note}
      >
        <span className="size-1.5 rounded-full bg-warn" />
        {compact ? "Offline echo, not an AI" : `Offline echo provider: replies are NOT from an AI model. ${meta.provider_note}`}
      </span>
    );
  }
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full border border-ink-700 bg-ink-900 px-2.5 py-1 text-xs text-ink-300"
      title={meta.provider_note}
    >
      <span className="size-1.5 rounded-full bg-cyan-accent" />
      <span className="font-mono">{meta.model}</span>
    </span>
  );
}
