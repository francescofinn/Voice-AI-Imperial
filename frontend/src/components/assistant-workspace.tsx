"use client";

import { useEffect, useRef, useState } from "react";
import { AudioLines, FileCheck2, GraduationCap, Keyboard, MessageSquare, Mic, Plus, RotateCcw, Send, Square } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Waveform } from "@/components/waveform";

const suggestions = [
  { topic: "Mitigating circumstances", question: "How do I request mitigating circumstances?", icon: FileCheck2 },
  { topic: "Resits", question: "What happens if I need to resit an exam?", icon: RotateCcw },
  { topic: "Progression", question: "What are the requirements to progress to the next year?", icon: GraduationCap },
];

export function AssistantWorkspace() {
  const [active, setActive] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [draft, setDraft] = useState("");
  const [question, setQuestion] = useState("");
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (!active) return;
    const start = Date.now();
    const timer = window.setInterval(() => setSeconds(Math.floor((Date.now() - start) / 1000)), 1000);
    return () => window.clearInterval(timer);
  }, [active]);

  function toggleDemo() {
    setSeconds(0);
    setActive(!active);
  }
  function selectQuestion(text: string) {
    setActive(false);
    setDraft(text);
    input.current?.focus();
  }
  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draft.trim()) return;
    setQuestion(draft.trim());
    setDraft("");
    setActive(false);
  }
  const time = [Math.floor(seconds / 60), seconds % 60].map(unit => String(unit).padStart(2, "0")).join(":");
  return (
    <div className="workspace-grid">
      <section className="console-and-input" aria-label="Assistant workspace">
        {question ? (
          <div className="text-console">
            <div className="console-toolbar">
              <span className="console-title"><MessageSquare size={17} />Text preview</span>
              <Button type="button" variant="outline" onClick={() => setQuestion("")}><AudioLines />Voice console</Button>
            </div>
            <div className="draft-preview" role="status">
              <span className="field-label">Your question</span>
              <p>{question}</p>
              <span className="draft-note">This preview shows your question locally. Policy answers and citations will appear here when the backend is connected.</span>
            </div>
          </div>
        ) : (
          <div className="voice-console">
            <div className="console-toolbar">
              <span className="console-title"><AudioLines size={18} />Voice console</span>
              <span className="console-status" role="status"><span className="status-dot" />{active ? "Demo running" : "Standby"}</span>
            </div>
            <div className="signal-art"><Waveform active={active} /></div>
            <div className="voice-actions">
              <h2>{active ? "Voice demo in progress" : "Start a conversation"}</h2>
              <p>{active ? "Simulated session · microphone off" : "Try the voice interface with your microphone off."}</p>
              <Button className="voice-toggle" onClick={toggleDemo} aria-pressed={active}>
                {active ? <Square size={16} fill="currentColor" /> : <Mic size={17} />}
                {active ? "End demo" : "Start voice demo"}
                {active && <span className="session-time" aria-hidden="true">{time}</span>}
              </Button>
            </div>
          </div>
        )}
        <form className="composer" onSubmit={submit}>
          <Keyboard size={21} strokeWidth={1.6} aria-hidden="true" />
          <label htmlFor="policy-question" className="sr-only">Type a policy question</label>
          <input id="policy-question" ref={input} type="text" autoComplete="off" maxLength={1500}
            placeholder="Type a policy question…" value={draft} onChange={event => setDraft(event.target.value)} />
          <Button size="icon" className="submit-question" type="submit" disabled={!draft.trim()} aria-label="Preview typed question"><Send size={17} /></Button>
        </form>
      </section>
      <aside className="suggestions" aria-labelledby="suggestions-title">
        <h2 id="suggestions-title">Suggested questions</h2>
        <p>Choose one to try in the text box.</p>
        <div className="question-list">
          {suggestions.map(({ topic, question: sample, icon: Icon }) => (
            <button className="question-card" key={topic} type="button" onClick={() => selectQuestion(sample)}>
              <span className="question-category"><Icon size={16} />{topic}</span>
              <span className="sample-question">{sample}</span>
              <Plus size={15} className="question-plus" aria-hidden="true" />
            </button>
          ))}
        </div>
      </aside>
    </div>
  );
}
