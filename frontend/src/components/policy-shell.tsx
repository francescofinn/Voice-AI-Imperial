"use client";

import { createContext, useContext, useMemo, useState, type Dispatch, type ReactNode, type SetStateAction } from "react";
import type { Turn } from "@/lib/conversation";
import type { ChatSummary } from "@/lib/chat-history";
import { ShellHeader } from "@/components/shell-header";
import { signedOutSession, type AccountSession } from "@/lib/account-session";

type SavedChat = ChatSummary & {
  draft: string;
  turns: Turn[];
};

const ChatContext = createContext<{
  draft: string;
  setDraft: Dispatch<SetStateAction<string>>;
  turns: Turn[];
  setTurns: Dispatch<SetStateAction<Turn[]>>;
  busy: boolean;
  setBusy: Dispatch<SetStateAction<boolean>>;
  chatVersion: number;
  setLastActivityAt: Dispatch<SetStateAction<number>>;
} | null>(null);

export function useChatState() {
  const state = useContext(ChatContext);
  if (!state) throw new Error("The assistant must be inside PolicyShell.");
  return state;
}

export function PolicyShell({ children, session = signedOutSession }: {
  children: ReactNode;
  session?: AccountSession;
}) {
  const [expanded, setExpanded] = useState(false);
  const scope = session.status === "authenticated" ? `account:${session.subject}` : session.status;

  return (
    <SessionWorkspace key={scope} session={session} expanded={expanded} onToggle={() => setExpanded(value => !value)}>
      {children}
    </SessionWorkspace>
  );
}

function SessionWorkspace({ children, session, expanded, onToggle }: {
  children: ReactNode;
  session: AccountSession;
  expanded: boolean;
  onToggle: () => void;
}) {
  const [draft, setDraft] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [chatVersion, setChatVersion] = useState(0);
  const [lastActivityAt, setLastActivityAt] = useState(0);
  const [recent, setRecent] = useState<SavedChat[]>([]);

  const active = useMemo(() => {
    const first = turns[0];
    if (!first) return undefined;
    return {
      id: first.id,
      lastActivityAt,
      title: first.question.replace(/\s+/g, " "),
      searchText: turns.flatMap(turn => [
        turn.question,
        ...(turn.state === "complete" && turn.answer.status !== "preview"
          ? turn.answer.blocks.flatMap(block => block.kind === "list" ? block.items : [block.text])
          : []),
      ]).join("\n").toLowerCase(),
      draft,
      turns,
    };
  }, [draft, turns, lastActivityAt]);

  const chats = (active ? [active, ...recent] : [...recent])
    .sort((left, right) => right.lastActivityAt - left.lastActivityAt);

  function switchChat(id?: string) {
    if (busy) return;
    if (id && id === active?.id) return;
    const selected = recent.find(chat => chat.id === id);
    setRecent(previous => {
      const remaining = previous.filter(chat => chat.id !== id);
      return active ? [active, ...remaining] : remaining;
    });
    setDraft(selected?.draft ?? "");
    setTurns(selected?.turns ?? []);
    setLastActivityAt(selected?.lastActivityAt ?? 0);
    setChatVersion(version => version + 1);
  }

  return (
    <ChatContext.Provider value={{ draft, setDraft, turns, setTurns, busy, setBusy, chatVersion, setLastActivityAt }}>
      <div className="policy-shell" data-expanded={expanded}>
        <ShellHeader session={session} expanded={expanded} onToggle={onToggle}
          chats={chats} activeId={active?.id} busy={busy}
          onNewChat={() => switchChat()} onOpenChat={switchChat} />
        <div className="policy-content">{children}</div>
      </div>
    </ChatContext.Provider>
  );
}
