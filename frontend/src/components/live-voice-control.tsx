"use client";

import { useEffect, useRef, useState } from "react";
import { Mic, MicOff, Play, Square } from "lucide-react";
import { startVoiceSession, type VoiceAdapter, type VoiceState, type VoiceTurn } from "@/lib/voice-client";

const labels: Record<VoiceState["phase"], string> = {
  permission: "Waiting for microphone permission",
  connecting: "Connecting",
  ready: "Connected · waiting for speech",
  listening: "Listening",
  processing: "Preparing a reply",
  error: "Voice unavailable",
};

export function LiveVoiceControl({ adapter, onTurn, disabled }: {
  adapter: VoiceAdapter;
  onTurn: (turn: VoiceTurn) => void;
  disabled: boolean;
}) {
  const [state, setState] = useState<VoiceState>();
  const [playback, setPlayback] = useState<"idle" | "speaking" | "blocked">("idle");
  const stopSession = useRef<() => void>(undefined);
  const clip = useRef<{ player: HTMLAudioElement; url: string }>(undefined);
  const active = Boolean(state && state.phase !== "error");

  function releaseClip() {
    const current = clip.current;
    clip.current = undefined;
    if (!current) return;
    current.player.pause();
    current.player.removeAttribute("src");
    URL.revokeObjectURL(current.url);
  }

  useEffect(() => () => {
    stopSession.current?.();
    releaseClip();
  }, [adapter]);

  async function play(current: NonNullable<typeof clip.current>) {
    try {
      await current.player.play();
    } catch {
      if (clip.current === current) setPlayback("blocked");
    }
  }

  function toggle() {
    if (active) {
      stopSession.current?.();
      releaseClip();
      setPlayback("idle");
      setState(undefined);
      return;
    }

    let verifiedTurn: string | undefined;
    stopSession.current = startVoiceSession(adapter, {
      onState(next) {
        if (next.phase === "error") {
          releaseClip();
          setPlayback("idle");
        }
        setState(next);
      },
      onEvent(event) {
        switch (event.kind) {
          case "answer":
            releaseClip();
            setPlayback("idle");
            verifiedTurn = event.turn.answer.status === "preview" ? undefined : event.turn.id;
            onTurn(event.turn);
            break;
          case "interrupt":
            verifiedTurn = undefined;
            releaseClip();
            setPlayback("idle");
            break;
          case "verified-audio": {
            if (!verifiedTurn || event.turnId !== verifiedTurn || !event.clip.size || !event.clip.type.startsWith("audio/")) break;
            verifiedTurn = undefined;
            const url = URL.createObjectURL(event.clip);
            const player = new Audio(url);
            const current = { player, url };
            clip.current = current;
            player.onplaying = () => {
              if (clip.current === current) setPlayback("speaking");
            };
            player.onended = () => {
              if (clip.current !== current) return;
              releaseClip();
              setPlayback("idle");
            };
            player.onerror = () => {
              if (clip.current !== current) return;
              releaseClip();
              setPlayback("idle");
            };
            void play(current);
            break;
          }
        }
      },
    });
  }

  return (
    <div>
      <button className="voice-toggle" type="button" aria-expanded={Boolean(state)} aria-controls="live-voice-status"
        disabled={disabled && !active} onClick={toggle}>
        {active ? <Square size={15} aria-hidden="true" /> : <Mic size={17} aria-hidden="true" />}
        {active ? "End live voice" : "Start live voice"}
      </button>
      <div id="live-voice-status" hidden={!state}>
        {state && <div className="voice-session">
          <div>
            <div role="status">
              <strong>{playback === "speaking" ? "Speaking · AI-generated audio" : labels[state.phase]}</strong>
              <span className="mic-state">
                {state.microphone ? <Mic size={14} aria-hidden="true" /> : <MicOff size={14} aria-hidden="true" />}
                {state.microphone ? "Microphone on" : "Microphone off"}
              </span>
              {state.phase === "error" && <p>{state.message}</p>}
            </div>
            {playback === "blocked" && <button className="inline-action" type="button" onClick={() => {
              if (clip.current) void play(clip.current);
            }}><Play size={15} aria-hidden="true" /> Play AI response</button>}
          </div>
        </div>}
      </div>
    </div>
  );
}
