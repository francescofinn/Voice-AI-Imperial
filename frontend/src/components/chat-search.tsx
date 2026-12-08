"use client";

import { MessageSquare, Search } from "lucide-react";
import { useState } from "react";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { groupChats, type ChatSummary } from "@/lib/chat-history";

export function ChatSearch({ chats, activeId, busy, onOpenChat }: {
  chats: ChatSummary[];
  activeId?: string;
  busy: boolean;
  onOpenChat: (id: string) => void;
}) {
  const [query, setQuery] = useState("");
  const [openedAt, setOpenedAt] = useState(0);
  const groups = groupChats(chats, query, openedAt);

  return (
    <Dialog onOpenChange={open => {
      if (open) {
        setQuery("");
        setOpenedAt(Date.now());
      }
    }}>
      <DialogTrigger className="sidebar-action" aria-label="Search chats" title="Search chats">
        <Search size={20} aria-hidden="true" /><span>Search chats</span>
      </DialogTrigger>
      <DialogContent className="about-dialog chat-search">
        <DialogTitle>Search chats</DialogTitle>
        <DialogDescription>Browse or search conversations from this open tab.</DialogDescription>
        <div className="chat-search-field">
          <Search size={18} aria-hidden="true" />
          <label className="sr-only" htmlFor="chat-search">Search questions or answers</label>
          <input id="chat-search" type="search" placeholder="Search questions or answers…" value={query}
            onChange={event => setQuery(event.target.value)} />
        </div>
        {groups.length > 0 ? (
          <div className="chat-search-history" aria-label="Chat history">
            {groups.map(({ label, chats }) => (
              <section className="chat-history-group" key={label} aria-label={label}>
                <h3>{label}</h3>
                <ul className="chat-results">
                  {chats.map(chat => (
                    <li key={chat.id}>
                      <DialogClose asChild>
                        <button type="button" disabled={busy} title={chat.title}
                          aria-current={activeId === chat.id ? "true" : undefined} onClick={() => onOpenChat(chat.id)}>
                          <MessageSquare size={16} aria-hidden="true" /><span>{chat.title}</span>
                        </button>
                      </DialogClose>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
        ) : (
          <p className="search-empty" role="status">
            {chats.length ? "No chats match this search." : "Your chats will appear here after you ask your first question."}
          </p>
        )}
      </DialogContent>
    </Dialog>
  );
}
