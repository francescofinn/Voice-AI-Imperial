"use client";

import * as Dropdown from "@radix-ui/react-dropdown-menu";
import { ChevronUp, LogIn, LogOut, RefreshCw, Shield, UserRound } from "lucide-react";
import { useRef, useState } from "react";
import { ChatPrivacyCopy, VoicePrivacyCopy } from "@/components/privacy-copy";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import type { AccountProfile, AccountSession } from "@/lib/account-session";

type AccountPanel = "profile" | "privacy";

function AccountAvatar({ name }: { name?: string }) {
  const initials = name?.trim().split(/\s+/u).slice(0, 2)
    .map(part => Array.from(part)[0]).join("").toLocaleUpperCase();

  return (
    <span className="account-avatar" aria-hidden="true">
      {initials || <UserRound size={18} />}
    </span>
  );
}

function ProfileDetails({ profile }: { profile: AccountProfile }) {
  const fields = [
    ["Degree programme", profile.programme],
    ["Study level", profile.studyLevel && { undergraduate: "Undergraduate", postgraduate: "Postgraduate" }[profile.studyLevel]],
    ["Academic entry cohort", profile.entryCohort],
  ].filter(([, value]) => value?.trim());

  return (
    <div className="account-profile">
      <div className="account-identity">
        <AccountAvatar name={profile.fullName} />
        <div>
          {profile.fullName && <strong>{profile.fullName}</strong>}
          {profile.email && <span>{profile.email}</span>}
          {!profile.fullName && !profile.email && <span>Signed in</span>}
        </div>
      </div>
      {fields.length > 0 && (
        <dl>
          {fields.map(([label, value]) => (
            <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
          ))}
        </dl>
      )}
    </div>
  );
}

export function SidebarAccount({ session }: { session: AccountSession }) {
  const trigger = useRef<HTMLButtonElement>(null);
  const dialogTitle = useRef<HTMLHeadingElement>(null);
  const nextPanel = useRef<AccountPanel>(undefined);
  const [panel, setPanel] = useState<AccountPanel>();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const profile = session.status === "authenticated" ? {
    ...session.profile,
    fullName: session.profile.fullName?.trim(),
    email: session.profile.email?.trim(),
  } : undefined;
  const label = session.status === "loading" ? "Checking session…"
    : session.status === "error" ? "Account unavailable"
    : profile ? profile.fullName || "Signed in" : "Sign in";

  async function run(action: () => Promise<void>, failure: string) {
    if (busy) return;
    setBusy(true);
    setNotice("");
    try {
      await action();
    } catch {
      setNotice(failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="sidebar-account">
      <Dropdown.Root>
        <Dropdown.Trigger ref={trigger} className="account-trigger"
          aria-label={profile ? `My account${profile.fullName ? `, ${profile.fullName}` : ""}` : label}
          aria-busy={busy || session.status === "loading"}>
          <AccountAvatar name={profile?.fullName} />
          <span className="account-trigger-copy">
            <strong>{label}</strong>
            {profile && <small>My account</small>}
          </span>
          <ChevronUp className="account-chevron" size={15} aria-hidden="true" />
        </Dropdown.Trigger>
        <Dropdown.Portal>
          <Dropdown.Content className="account-menu" side="top" align="start" sideOffset={8} collisionPadding={12}
            onCloseAutoFocus={event => {
              if (!nextPanel.current) return;
              event.preventDefault();
              setPanel(nextPanel.current);
              nextPanel.current = undefined;
            }}>
            <Dropdown.Label className="account-menu-heading">
              <strong>{profile ? profile.fullName || "Signed in" : "Policy Desk account"}</strong>
              {profile?.email && <span>{profile.email}</span>}
              {session.status === "expired" && <span>Your session expired. Sign in again to continue.</span>}
              {session.status === "loading" && <span>Checking your account session…</span>}
              {session.status === "error" && <span>We couldn’t check your account session.</span>}
              {notice && <span role="alert">{notice}</span>}
            </Dropdown.Label>
            <Dropdown.Separator className="account-menu-divider" />
            {profile && (
              <Dropdown.Item className="account-menu-item" onSelect={() => { nextPanel.current = "profile"; }}>
                <UserRound size={17} aria-hidden="true" /> My account
              </Dropdown.Item>
            )}
            {(session.status === "signed-out" || session.status === "expired") && (
              <Dropdown.Item className="account-menu-item" disabled={!session.signIn || busy} onSelect={event => {
                event.preventDefault();
                if (session.signIn) void run(session.signIn, "Couldn’t sign in. Try again.");
              }}>
                <LogIn size={17} aria-hidden="true" /> Sign in
              </Dropdown.Item>
            )}
            {session.status === "error" && session.retry && (
              <Dropdown.Item className="account-menu-item" disabled={busy} onSelect={event => {
                event.preventDefault();
                if (session.retry) void run(session.retry, "Couldn’t check your session. Try again.");
              }}>
                <RefreshCw size={17} aria-hidden="true" /> Retry
              </Dropdown.Item>
            )}
            <Dropdown.Item className="account-menu-item" onSelect={() => { nextPanel.current = "privacy"; }}>
              <Shield size={17} aria-hidden="true" /> Privacy and data
            </Dropdown.Item>
            {session.status === "authenticated" && (
              <Dropdown.Item className="account-menu-item" disabled={busy} onSelect={event => {
                event.preventDefault();
                void run(session.signOut, "Couldn’t sign out. Try again.");
              }}>
                <LogOut size={17} aria-hidden="true" /> Sign out
              </Dropdown.Item>
            )}
          </Dropdown.Content>
        </Dropdown.Portal>
      </Dropdown.Root>
      <Dialog open={Boolean(panel)} onOpenChange={open => { if (!open) setPanel(undefined); }}>
        <DialogContent className="about-dialog account-dialog"
          onOpenAutoFocus={event => { event.preventDefault(); dialogTitle.current?.focus(); }}
          onCloseAutoFocus={event => { event.preventDefault(); trigger.current?.focus(); }}>
          <DialogTitle ref={dialogTitle} tabIndex={-1}>{panel === "profile" ? "My account" : "Privacy and data"}</DialogTitle>
          <DialogDescription>
            {panel === "profile" ? "Profile details available to Policy Desk." : "How the current Policy Desk interface handles chats and voice."}
          </DialogDescription>
          {panel === "profile" && profile ? <ProfileDetails profile={profile} /> : (
            <div className="account-privacy">
              <h3>Chats</h3>
              <ChatPrivacyCopy />
              <p>Changing accounts or signing out clears the chats and drafts held by this interface.</p>
              <h3>Voice</h3>
              <VoicePrivacyCopy />
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
