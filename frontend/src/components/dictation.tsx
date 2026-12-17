"use client";

import { Mic, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { transcribeRecording } from "@/lib/api-client";
import { durationSeconds, recordingWav } from "@/lib/transcription";

type Phase = "idle" | "requesting" | "recording" | "transcribing";

export function useDictation(onTranscript: (text: string) => boolean) {
  const [phase, setPhase] = useState<Phase>("idle");
  const [notice, setNotice] = useState("");
  const session = useRef<AbortController | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const accept = useRef(onTranscript);
  useEffect(() => { accept.current = onTranscript; }, [onTranscript]);
  useEffect(() => () => session.current?.abort(), []);

  // Cancel permission requests, active capture and in-flight uploads on navigation.
  function finish(message = "") {
    session.current?.abort();
    session.current = null;
    recorder.current = null;
    setPhase("idle");
    setNotice(message);
  }

  async function start() {
    if (session.current) return;
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setNotice("Recording requires a supported browser on HTTPS or localhost.");
      return;
    }
    const controller = new AbortController();
    const { signal } = controller;
    session.current = controller;
    setPhase("requesting");
    setNotice("Waiting for microphone permission…");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const release = () => stream.getTracks().forEach(track => track.stop());
      if (signal.aborted) return release();
      signal.addEventListener("abort", release, { once: true });
      const capture = new MediaRecorder(stream);
      recorder.current = capture;
      const chunks: Blob[] = [];
      capture.ondataavailable = event => { if (!signal.aborted) chunks.push(event.data); };
      capture.onerror = () => { if (!signal.aborted) finish("Recording failed. Try again."); };
      capture.onstop = async () => {
        window.clearTimeout(timer);
        release();
        if (signal.aborted) return;
        setPhase("transcribing");
        setNotice("Transcribing…");
        try {
          const wav = await recordingWav(new Blob(chunks, { type: capture.mimeType }));
          if (signal.aborted) return;
          const text = await transcribeRecording(wav, signal);
          if (signal.aborted) return;
          if (!text) return finish("No speech detected. Try again.");
          finish(accept.current(text) ? "Transcript added. Review before sending."
            : "Recording exceeds the question limit. Try a shorter recording.");
        } catch {
          if (!signal.aborted) finish("Couldn’t transcribe the recording. Try again or type your question.");
        }
      };
      capture.start();
      setPhase("recording");
      setNotice("Recording up to 60 seconds. Stop to send audio to Cloudflare.");
      const timer = window.setTimeout(() => {
        if (capture.state === "recording") capture.stop();
      }, durationSeconds * 1000);
      signal.addEventListener("abort", () => window.clearTimeout(timer), { once: true });
    } catch {
      if (!signal.aborted) finish("Microphone unavailable. Check browser permissions.");
    }
  }

  function toggle() {
    if (phase === "idle") void start();
    else if (recorder.current?.state === "recording") recorder.current.stop();
  }

  const active = phase !== "idle";
  const label = active ? "Stop and transcribe" : "Dictate question with Cloudflare Whisper";
  return { active, notice, cancel: () => finish(), button: (
    <button type="button" className="voice-toggle" title={label} aria-label={label}
      aria-pressed={active} disabled={phase === "requesting" || phase === "transcribing"}
      onClick={toggle}>
      {active ? <Square size={15} aria-hidden /> : <Mic size={17} aria-hidden />}
    </button>
  ) };
}
