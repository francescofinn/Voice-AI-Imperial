"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { BookOpen, CircleHelp, MessageSquare, Plus } from "lucide-react";
import { AboutPolicyDesk } from "@/components/about-policy-desk";
import { SidebarAccount } from "@/components/sidebar-account";
import { ChatSearch } from "@/components/chat-search";
import { Dialog, DialogTrigger } from "@/components/ui/dialog";
import type { ChatSummary } from "@/lib/chat-history";
import type { AccountSession } from "@/lib/account-session";

type SidebarProps = {
  session: AccountSession;
  expanded: boolean;
  onToggle: () => void;
  chats: ChatSummary[];
  activeId?: string;
  busy: boolean;
  onNewChat: () => void;
  onOpenChat: (id: string) => void;
};

export function ShellHeader({ session, expanded, onToggle, chats, activeId, busy, onNewChat, onOpenChat }: SidebarProps) {
  const path = usePathname();
  const router = useRouter();
  function openChat(id: string) {
    onOpenChat(id);
    router.push("/");
  }

  return (
    <aside className="sidebar" aria-label="Policy Desk">
      <div className="sidebar-inner">
        <div className="sidebar-top">
          <div className="sidebar-brand">
            <button type="button" className="logo-toggle"
              aria-label={expanded ? "Collapse sidebar" : "Expand sidebar"}
              title={expanded ? "Collapse sidebar" : "Expand sidebar"}
              aria-expanded={expanded} aria-controls="sidebar-nav" onClick={onToggle}>
              <Image src="/imperial-I.jpeg" width={36} height={36} alt="Imperial College London" unoptimized />
            </button>
            <span className="sidebar-brand-text" aria-hidden={!expanded}><strong>Policy Desk</strong><small>Imperial College London</small></span>
          </div>

          <nav id="sidebar-nav" className="sidebar-nav" aria-label="Main navigation">
            <button className="sidebar-action" type="button" aria-label="New chat" title="New chat" disabled={busy}
              onClick={() => { onNewChat(); router.push("/"); }}>
              <Plus size={21} aria-hidden="true" /><span>New chat</span>
            </button>
            <ChatSearch chats={chats} activeId={path === "/" ? activeId : undefined} busy={busy} onOpenChat={openChat} />
            <Link className="sidebar-action" href="/sources" aria-current={path === "/sources" ? "page" : undefined}
              aria-label="Browse source library" title="Browse source library">
              <BookOpen size={20} aria-hidden="true" /><span>Browse source library</span>
            </Link>
          </nav>
        </div>

        {expanded && chats.length > 0 && (
          <section className="recent-chats" aria-labelledby="recent-chats-title">
            <h2 id="recent-chats-title">Recent chats</h2>
            <ul className="chat-results">
              {chats.map(chat => (
                <li key={chat.id}>
                  <button type="button" disabled={busy} aria-current={path === "/" && chat.id === activeId ? "true" : undefined}
                    onClick={() => openChat(chat.id)} title={chat.title}>
                    <MessageSquare size={16} aria-hidden="true" /><span>{chat.title}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        <div className="sidebar-bottom">
          <div className="sidebar-help">
            <Dialog>
              <DialogTrigger className="sidebar-action" aria-label="Help and information" title="Help and information">
                <CircleHelp size={20} aria-hidden="true" /><span>Help</span>
              </DialogTrigger>
              <AboutPolicyDesk />
            </Dialog>
          </div>
          <SidebarAccount session={session} />
        </div>
      </div>
    </aside>
  );
}
