"use client";

import { useEffect, useState } from "react";
import { MicOff } from "lucide-react";
import { Waveform } from "@/components/waveform";

export function VoiceSession() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const start = performance.now();
    const timer = window.setInterval(() => setSeconds(Math.floor((performance.now() - start) / 1000)), 250);
    return () => window.clearInterval(timer);
  }, []);

  const time = [Math.floor(seconds / 60), seconds % 60].map(value => String(value).padStart(2, "0")).join(":");
  return (
    <div className="voice-session">
      <span className="voice-wave"><Waveform active /></span>
      <div><strong>Simulated session</strong><span className="mic-state"><MicOff size={14} aria-hidden="true" /> Microphone off</span></div>
      <time>{time}</time>
    </div>
  );
}
