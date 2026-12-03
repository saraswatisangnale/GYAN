import { useCallback, useEffect, useState } from "react";
import { ApiError, api } from "./api/client";
import type { Conversation, Meta, Project, User } from "./api/types";
import { AuthScreen } from "./components/AuthScreen";
import { ChatView } from "./components/ChatView";
import { SettingsDialog } from "./components/SettingsDialog";
import { Sidebar } from "./components/Sidebar";

function Workspace({ user, onSignedOut }: { user: User; onSignedOut: () => void }) {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [pendingFirst, setPendingFirst] = useState<string | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    api.meta().then(setMeta).catch(() => setMeta(null));
    api.projects()
      .then((ps) => {
        setProjects(ps);
        setProjectId(ps[0]?.id ?? null);
      })
      .catch((e: ApiError) => setLoadError(e.message));
  }, []);

  const refreshConversations = useCallback(() => {
    if (!projectId) return;
    api.conversations(projectId).then(setConversations).catch((e: ApiError) => setLoadError(e.message));
  }, [projectId]);

  useEffect(refreshConversations, [refreshConversations]);

  async function startConversation(first: string): Promise<boolean> {
    if (!projectId) return false;
    try {
      const conv = await api.createConversation(projectId);
      setPendingFirst(first);
      setActiveId(conv.id);
      refreshConversations();
      return true;
    } catch (e) {
      setLoadError((e as ApiError).message);
      return false;
    }
  }

  async function logout() {
    try {
      await api.logout();
    } finally {
      onSignedOut();
    }
  }

  return (
    <div className="flex h-full">
      <Sidebar
        user={user}
        projects={projects}
        projectId={projectId}
        onSelectProject={(id) => { setProjectId(id); setActiveId(null); }}
        onProjectCreated={(p) => { setProjects((ps) => [...ps, p]); setProjectId(p.id); setActiveId(null); }}
        conversations={conversations}
        activeId={activeId}
        onSelect={setActiveId}
        onChanged={refreshConversations}
        onOpenSettings={() => setSettingsOpen(true)}
        onLogout={() => void logout()}
      />
      <main className="min-w-0 flex-1 bg-ink-950">
        {loadError && (
          <p role="alert" className="border-b border-bad/40 bg-bad/10 px-6 py-2 text-sm text-bad">{loadError}</p>
        )}
        <ChatView
          conversationId={activeId}
          meta={meta}
          onChanged={refreshConversations}
          onStartConversation={startConversation}
          pendingFirstMessage={pendingFirst}
          clearPendingFirstMessage={() => setPendingFirst(null)}
        />
      </main>
      {settingsOpen && (
        <SettingsDialog user={user} meta={meta} onClose={() => setSettingsOpen(false)} onAccountDeleted={onSignedOut} />
      )}
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState<User | null | undefined>(undefined);
  const [bootError, setBootError] = useState<string | null>(null);

  useEffect(() => {
    api.me()
      .then(setUser)
      .catch((e: ApiError) => {
        if (e.status === 401) setUser(null);
        else setBootError(e.message);
      });
  }, []);

  if (bootError)
    return (
      <main className="grid h-full place-items-center p-6 text-center">
        <div>
          <p role="alert" className="text-bad">{bootError}</p>
          <button type="button" onClick={() => location.reload()} className="mt-3 rounded-md border border-ink-600 px-3 py-1.5 text-sm hover:bg-ink-800">Retry</button>
        </div>
      </main>
    );
  if (user === undefined) return <main className="grid h-full place-items-center text-sm text-ink-400">Loading…</main>;
  if (user === null) return <AuthScreen onAuthed={setUser} />;
  return <Workspace user={user} onSignedOut={() => setUser(null)} />;
}
