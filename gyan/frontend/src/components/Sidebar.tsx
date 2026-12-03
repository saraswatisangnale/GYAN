import { Check, FolderPlus, LogOut, MessageSquarePlus, Pencil, Search, Settings, Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";
import { ApiError, api } from "../api/client";
import type { Conversation, Project, SearchHit, User } from "../api/types";

interface Props {
  user: User;
  projects: Project[];
  projectId: string | null;
  onSelectProject: (id: string) => void;
  onProjectCreated: (p: Project) => void;
  conversations: Conversation[];
  activeId: string | null;
  onSelect: (id: string | null) => void;
  onChanged: () => void;
  onOpenSettings: () => void;
  onLogout: () => void;
}

function ConversationRow({ c, active, onSelect, onChanged, onDeleted }: {
  c: Conversation; active: boolean; onSelect: () => void; onChanged: () => void; onDeleted: () => void;
}) {
  const [mode, setMode] = useState<"view" | "rename" | "confirm-delete">("view");
  const [title, setTitle] = useState(c.title);
  const [error, setError] = useState<string | null>(null);

  async function rename() {
    if (!title.trim()) return;
    try {
      await api.renameConversation(c.id, title.trim());
      setMode("view");
      onChanged();
    } catch (e) {
      setError((e as ApiError).message);
    }
  }
  async function remove() {
    try {
      await api.deleteConversation(c.id);
      onDeleted();
    } catch (e) {
      setError((e as ApiError).message);
      setMode("view");
    }
  }

  if (mode === "rename") {
    return (
      <li className="flex items-center gap-1 px-2 py-1">
        <label htmlFor={`rename-${c.id}`} className="sr-only">Conversation title</label>
        <input
          id={`rename-${c.id}`}
          autoFocus
          value={title}
          maxLength={200}
          onChange={(e) => setTitle(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") void rename();
            if (e.key === "Escape") setMode("view");
          }}
          className="min-w-0 flex-1 rounded border border-ink-600 bg-ink-950 px-2 py-1 text-sm"
        />
        <button type="button" aria-label="Save title" onClick={() => void rename()} className="p-1 text-ink-300 hover:text-ok"><Check size={15} /></button>
        <button type="button" aria-label="Cancel rename" onClick={() => setMode("view")} className="p-1 text-ink-300 hover:text-ink-100"><X size={15} /></button>
      </li>
    );
  }
  if (mode === "confirm-delete") {
    return (
      <li className="mx-1 rounded-md border border-bad/40 bg-bad/10 px-2 py-2 text-xs">
        <p className="text-ink-100">Delete “{c.title}” and all its messages? This cannot be undone.</p>
        <div className="mt-2 flex justify-end gap-2">
          <button type="button" onClick={() => setMode("view")} className="rounded px-2 py-1 text-ink-300 hover:bg-ink-700">Cancel</button>
          <button type="button" onClick={() => void remove()} className="rounded bg-bad px-2 py-1 font-medium text-ink-950">Delete</button>
        </div>
      </li>
    );
  }
  return (
    <li className="group relative">
      <button
        type="button"
        onClick={onSelect}
        aria-current={active ? "page" : undefined}
        className={`w-full truncate rounded-md px-3 py-2 pr-16 text-left text-sm transition ${active ? "bg-ink-800 text-ink-100" : "text-ink-300 hover:bg-ink-850 hover:text-ink-100"}`}
      >
        {c.title}
      </button>
      <div className="absolute right-1 top-1/2 hidden -translate-y-1/2 gap-0.5 group-focus-within:flex group-hover:flex">
        <button type="button" aria-label={`Rename ${c.title}`} onClick={() => setMode("rename")} className="rounded p-1 text-ink-400 hover:text-ink-100"><Pencil size={14} /></button>
        <button type="button" aria-label={`Delete ${c.title}`} onClick={() => setMode("confirm-delete")} className="rounded p-1 text-ink-400 hover:text-bad"><Trash2 size={14} /></button>
      </div>
      {error && <p role="alert" className="px-3 pb-1 text-xs text-bad">{error}</p>}
    </li>
  );
}

export function Sidebar(p: Props) {
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[] | null>(null);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [newProject, setNewProject] = useState<string | null>(null);

  useEffect(() => {
    const q = query.trim();
    if (!q) {
      setHits(null);
      return;
    }
    const t = setTimeout(async () => {
      try {
        setHits(await api.search(q));
        setSearchError(null);
      } catch (e) {
        setSearchError((e as ApiError).message);
      }
    }, 250);
    return () => clearTimeout(t);
  }, [query]);

  async function createProject() {
    const name = newProject?.trim();
    if (!name) return;
    const proj = await api.createProject(name);
    setNewProject(null);
    p.onProjectCreated(proj);
  }

  return (
    <nav aria-label="Conversations" className="flex h-full w-72 shrink-0 flex-col border-r border-ink-800 bg-ink-900">
      <div className="flex items-center gap-2 px-4 pb-3 pt-4">
        <div className="grid size-7 place-items-center rounded-lg bg-gradient-to-br from-violet-deep to-cyan-accent/70 text-xs font-bold text-white">Æ</div>
        <span className="text-sm font-semibold tracking-[0.2em]">GYAN</span>
      </div>

      <div className="px-3">
        <label htmlFor="project" className="mb-1 block text-[11px] uppercase tracking-wider text-ink-400">Project</label>
        <div className="flex gap-1">
          <select
            id="project"
            value={p.projectId ?? ""}
            onChange={(e) => p.onSelectProject(e.target.value)}
            className="min-w-0 flex-1 rounded-md border border-ink-700 bg-ink-850 px-2 py-1.5 text-sm"
          >
            {p.projects.map((proj) => (
              <option key={proj.id} value={proj.id}>{proj.name}</option>
            ))}
          </select>
          <button type="button" aria-label="New project" title="New project" onClick={() => setNewProject("")} className="rounded-md border border-ink-700 px-2 text-ink-300 hover:bg-ink-800">
            <FolderPlus size={15} />
          </button>
        </div>
        {newProject !== null && (
          <form className="mt-2 flex gap-1" onSubmit={(e) => { e.preventDefault(); void createProject(); }}>
            <label htmlFor="new-project" className="sr-only">Project name</label>
            <input id="new-project" autoFocus maxLength={200} value={newProject} onChange={(e) => setNewProject(e.target.value)}
              onKeyDown={(e) => e.key === "Escape" && setNewProject(null)}
              placeholder="Project name" className="min-w-0 flex-1 rounded-md border border-ink-600 bg-ink-950 px-2 py-1 text-sm" />
            <button type="submit" className="rounded-md bg-violet-deep px-2 text-sm text-white">Add</button>
          </form>
        )}

        <button
          type="button"
          onClick={() => p.onSelect(null)}
          className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg border border-violet-accent/40 bg-violet-deep/15 px-3 py-2 text-sm font-medium text-ink-100 transition hover:bg-violet-deep/30"
        >
          <MessageSquarePlus size={16} /> New conversation
        </button>

        <div className="relative mt-3">
          <Search size={14} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-400" />
          <label htmlFor="search" className="sr-only">Search conversations</label>
          <input
            id="search"
            type="search"
            value={query}
            maxLength={200}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search all conversations"
            className="w-full rounded-md border border-ink-700 bg-ink-850 py-1.5 pl-8 pr-2 text-sm placeholder:text-ink-400"
          />
        </div>
      </div>

      <div className="mt-3 min-h-0 flex-1 overflow-y-auto px-1 pb-2">
        {hits !== null ? (
          <>
            <p className="px-3 py-1 text-[11px] uppercase tracking-wider text-ink-400">
              {searchError ? searchError : `${hits.length} result${hits.length === 1 ? "" : "s"}`}
            </p>
            <ul>
              {hits.map((h) => (
                <li key={h.conversation_id}>
                  <button type="button" onClick={() => { p.onSelect(h.conversation_id); setQuery(""); }}
                    className="w-full rounded-md px-3 py-2 text-left hover:bg-ink-850">
                    <span className="block truncate text-sm text-ink-100">{h.conversation_title}</span>
                    <span className="line-clamp-2 text-xs text-ink-400">{h.snippet}</span>
                  </button>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <ul>
            {p.conversations.length === 0 && <li className="px-3 py-2 text-xs text-ink-400">No conversations in this project yet.</li>}
            {p.conversations.map((c) => (
              <ConversationRow
                key={c.id}
                c={c}
                active={c.id === p.activeId}
                onSelect={() => p.onSelect(c.id)}
                onChanged={p.onChanged}
                onDeleted={() => {
                  if (c.id === p.activeId) p.onSelect(null);
                  p.onChanged();
                }}
              />
            ))}
          </ul>
        )}
      </div>

      <div className="flex items-center gap-1 border-t border-ink-800 px-3 py-2">
        <span className="min-w-0 flex-1 truncate text-xs text-ink-400" title={p.user.email}>{p.user.email}</span>
        <button type="button" aria-label="Settings and privacy" title="Settings and privacy" onClick={p.onOpenSettings} className="rounded p-1.5 text-ink-400 hover:bg-ink-800 hover:text-ink-100"><Settings size={16} /></button>
        <button type="button" aria-label="Sign out" title="Sign out" onClick={p.onLogout} className="rounded p-1.5 text-ink-400 hover:bg-ink-800 hover:text-ink-100"><LogOut size={16} /></button>
      </div>
    </nav>
  );
}
