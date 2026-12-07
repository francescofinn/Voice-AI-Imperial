"use client";

import { ArrowUp, Mic, Square } from "lucide-react";
import { useState, type RefObject } from "react";
import { Button } from "@/components/ui/button";
import { VoiceSession } from "@/components/voice-session";
import { LiveVoiceControl } from "@/components/live-voice-control";
import type { VoiceAdapter, VoiceTurn } from "@/lib/voice-client";

export function MessageComposer({ input, draft, busy, onDraft, onSend, onInputFocus, voiceAdapter, onVoiceTurn }: {
  input: RefObject<HTMLTextAreaElement | null>;
  draft: string;
  busy: boolean;
  onDraft: (value: string) => void;
  onSend: () => void;
  onInputFocus: (focused: boolean) => void;
  voiceAdapter?: VoiceAdapter;
  onVoiceTurn: (turn: VoiceTurn) => void;
}) {
  const [voiceActive, setVoiceActive] = useState(false);
  const canSend = Boolean(draft.trim()) && !busy;

  return (
    <div className="composer-area">
      <form className="composer" onSubmit={(event) => {
        event.preventDefault();
        if (!canSend) return;
        setVoiceActive(false);
        onSend();
      }}>
        <label htmlFor="policy-question" className="sr-only">Ask a policy question</label>
        <textarea id="policy-question" ref={input} rows={1} value={draft}
          autoComplete="off" maxLength={1500} placeholder="Ask Policy Desk…"
          onChange={event => onDraft(event.target.value)}
          onFocus={() => onInputFocus(true)}
          onBlur={() => onInputFocus(false)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              if (!event.repeat) event.currentTarget.form?.requestSubmit();
            }
          }}
        />
        <div className="composer-actions">
          <button className="voice-toggle demo-toggle" type="button" aria-expanded={voiceActive}
            aria-label={voiceActive ? "End voice demo" : "Voice demo"}
            title={voiceActive ? "End voice demo" : "Voice demo"}
            aria-controls="voice-preview" onClick={() => setVoiceActive(!voiceActive)}>
            {voiceActive ? <Square size={15} aria-hidden="true" /> : <Mic size={17} aria-hidden="true" />}
          </button>
          <Button size="icon" className="send-question" type="submit" disabled={!canSend} aria-label="Send question">
            <ArrowUp aria-hidden="true" />
          </Button>
        </div>
      </form>
      <div id="voice-preview" hidden={!voiceActive}>
        {voiceActive && <VoiceSession />}
      </div>
      {voiceAdapter && <LiveVoiceControl adapter={voiceAdapter} onTurn={onVoiceTurn} disabled={voiceActive} />}
      <div className="sr-only" role="status">{voiceActive ? "Simulated voice session started. Microphone off." : ""}</div>
      <p className="trust-note">Verify important academic decisions with official Imperial sources or university staff.</p>
    </div>
  );
}
