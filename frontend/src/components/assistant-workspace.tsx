"use client";

import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { ArrowDown, BookOpen, ClipboardList, GraduationCap, HeartHandshake } from "lucide-react";
import { ConversationTurn } from "@/components/conversation-turn";
import { MessageComposer } from "@/components/message-composer";
import { useChatState } from "@/components/policy-shell";
import { RotatingHeading } from "@/components/rotating-heading";
import { AnswerServiceError, requestAnswer } from "@/lib/api-client";
import type { QuestionTurn, Turn } from "@/lib/conversation";
import type { VoiceAdapter, VoiceTurn } from "@/lib/voice-client";

const suggestions = [
  { topic: "Mitigating circumstances", question: "How do I apply for mitigating circumstances?", icon: HeartHandshake },
  { topic: "Exams and resits", question: "What happens if I fail an exam?", icon: ClipboardList },
  { topic: "Academic progression", question: "What are the requirements for progressing to the next academic year?", icon: GraduationCap },
  { topic: "Course regulations", question: "Where can I find my course regulations?", icon: BookOpen },
];

export function AssistantWorkspace({ voiceAdapter }: { voiceAdapter?: VoiceAdapter }) {
  const { draft, setDraft, turns, setTurns, busy, setBusy, chatVersion, setLastActivityAt } = useChatState();
  const [notice, setNotice] = useState("");
  const [inputFocused, setInputFocused] = useState(false);
  const [showLatest, setShowLatest] = useState(false);
  const pending = useRef<AbortController>(null);
  const followLatest = useRef(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const latest = useRef<HTMLDivElement>(null);
  const dock = useRef<HTMLDivElement>(null);
  const hasTurns = turns.length > 0;

  useEffect(() => () => {
    const request = pending.current;
    if (!request) return;
    request.abort();
    setTurns(previous => previous.map(turn => turn.state === "pending"
      ? { ...turn, state: "error", message: "This request was stopped when you left the assistant. You can retry it here.", retryable: true }
      : turn));
    setBusy(false);
  }, [setTurns, setBusy]);

  useEffect(() => {
    if (chatVersion > 0) input.current?.focus();
  }, [chatVersion]);

  useEffect(() => {
    if (!hasTurns) return;
    const marker = latest.current;
    const composer = dock.current;
    if (!marker || !composer) return;
    let visibility: IntersectionObserver | undefined;
    const resize = new ResizeObserver(() => {
      marker.style.scrollMarginBottom = `${composer.offsetHeight + 12}px`;
      visibility?.disconnect();
      visibility = new IntersectionObserver(([entry]) => {
        setShowLatest(!entry.isIntersecting && entry.boundingClientRect.top >= 0);
      }, { rootMargin: `0px 0px -${composer.offsetHeight}px 0px` });
      visibility.observe(marker);
    });
    resize.observe(composer);
    return () => {
      resize.disconnect();
      visibility?.disconnect();
    };
  }, [hasTurns]);

  useEffect(() => {
    if (followLatest.current) {
      latest.current?.scrollIntoView({ block: "nearest" });
      followLatest.current = false;
    }
  }, [turns]);

  async function send(turn: QuestionTurn, retry = false) {
    if (pending.current) return;
    const request = new AbortController();
    pending.current = request;
    setLastActivityAt(Date.now());
    setBusy(true);
    setNotice("Preparing a reply.");
    followLatest.current = !retry;
    const waiting: Turn = { ...turn, state: "pending" };
    setTurns(previous => retry ? previous.map(item => item.id === turn.id ? waiting : item) : [...previous, waiting]);

    function settle(completed: Turn, status: string) {
      const marker = latest.current?.getBoundingClientRect();
      const dockTop = dock.current?.getBoundingClientRect().top;
      if (!retry && marker && dockTop !== undefined && marker.bottom <= dockTop + 24 && marker.top >= 0) {
        followLatest.current = true;
      }
      setTurns(previous => previous.map(item => item.id === turn.id ? completed : item));
      setNotice(status);
    }

    try {
      const answer = await requestAnswer(turn, request.signal);
      if (request.signal.aborted) return;
      settle({ ...turn, state: "complete", answer }, answer.status === "preview" ? "Question added. Policy answers are unavailable in this preview." : "Reply ready.");
    } catch (error) {
      if (request.signal.aborted) return;
      const message = error instanceof AnswerServiceError ? error.message : "The answer service could not complete this request.";
      settle({ ...turn, state: "error", message, retryable: error instanceof AnswerServiceError && error.retryable }, message);
    } finally {
      pending.current = null;
      if (!request.signal.aborted) setBusy(false);
    }
  }

  function submit() {
    const question = draft.trim();
    if (!question || pending.current) return;
    // The preview also runs on local HTTP hosts where randomUUID may be unavailable.
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    bytes[6] = (bytes[6] & 15) | 64;
    bytes[8] = (bytes[8] & 63) | 128;
    const hex = Array.from(bytes, value => value.toString(16).padStart(2, "0")).join("");
    const id = [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
    setDraft("");
    input.current?.focus({ preventScroll: true });
    void send({ id, question });
  }

  function addVoiceTurn(turn: VoiceTurn) {
    setLastActivityAt(Date.now());
    setTurns(previous => previous.some(item => item.id === turn.id)
      ? previous
      : [...previous, { ...turn, state: "complete" }]);
    setNotice("Voice reply ready.");
  }

  return (
    <>
      {!hasTurns && (
        <div className="hero-atmosphere" aria-hidden="true">
          <Image src="/policy-aurora-ribbon.svg" alt="" width={1440} height={460} unoptimized />
        </div>
      )}
      <main id="main-content" tabIndex={-1} className={hasTurns ? "workspace workspace-chat" : "workspace workspace-welcome"}>
        {hasTurns ? (
          <section className="thread" aria-labelledby="conversation-title">
            <h1 className="sr-only" id="conversation-title">Policy conversation</h1>
            {turns.map(turn => (
              <ConversationTurn key={turn.id} turn={turn} onRetry={busy ? undefined : () => void send(turn, true)} />
            ))}
            <div ref={latest} className="latest-marker" />
          </section>
        ) : (
          <RotatingHeading paused={inputFocused || Boolean(draft)} />
        )}
        <div ref={dock} className="composer-dock">
          {hasTurns && showLatest && <button className="latest-button" type="button" onClick={() => {
            latest.current?.scrollIntoView({ block: "end" });
            input.current?.focus({ preventScroll: true });
          }}><ArrowDown size={16} aria-hidden="true" /> Latest message</button>}
          <MessageComposer key={chatVersion} input={input} draft={draft} busy={busy} onDraft={setDraft} onSend={submit}
            onInputFocus={setInputFocused}
            voiceAdapter={voiceAdapter} onVoiceTurn={addVoiceTurn} />
        </div>
        {!hasTurns && (
          <section className="discovery" aria-labelledby="suggestions-title">
            <h2 className="sr-only" id="suggestions-title">Suggested questions</h2>
            <div className="suggestion-grid">
              {suggestions.map(({ topic, question, icon: Icon }) => (
                <button key={topic} type="button" className="suggestion" onClick={() => {
                  setDraft(question);
                  input.current?.focus();
                }}>
                  <Icon size={17} aria-hidden="true" />
                  <span>{topic}</span>
                </button>
              ))}
            </div>
          </section>
        )}
        <span className="sr-only" role="status">{notice}</span>
      </main>
    </>
  );
}
