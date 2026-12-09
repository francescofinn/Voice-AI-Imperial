"use client";

import Link from "next/link";
import { BookOpen, Copy, RotateCcw } from "lucide-react";
import { useState } from "react";
import { PolicyDocumentLink } from "@/components/policy-document-link";
import { sourceHref, type Citation, type Turn } from "@/lib/conversation";

function CitationList({ citations }: { citations: Citation[] }) {
  return (
    <details className="citations">
      <summary>Sources ({citations.length})</summary>
      <ol>
        {citations.map((citation) => {
          const href = sourceHref(citation.url);
          const metadata = [
            citation.section,
            citation.pageLabel && `Page ${citation.pageLabel}`,
            citation.academicYear,
            citation.version,
          ].filter(Boolean).join(" · ");
          return (
            <li key={citation.id}>
              <strong>{citation.title}</strong>
              {metadata && <p>{metadata}</p>}
              {citation.excerpt && <blockquote>{citation.excerpt}</blockquote>}
              {href ? (
                <PolicyDocumentLink document={{
                  title: citation.title, url: href, metadata, viewerPage: citation.viewerPage,
                }}>Open official source</PolicyDocumentLink>
              ) : <p>Source link unavailable.</p>}
            </li>
          );
        })}
      </ol>
    </details>
  );
}

export function ConversationTurn({ turn, onRetry }: { turn: Turn; onRetry?: () => void }) {
  const [copyStatus, setCopyStatus] = useState("");
  const answer = turn.state === "complete" ? turn.answer : undefined;
  const isPreview = answer?.status === "preview";

  async function copyAnswer() {
    if (!answer) return;
    const text = answer.blocks.map(block =>
      block.kind === "list" ? block.items.map(item => `- ${item}`).join("\n") : block.text,
    ).join("\n\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopyStatus("Copied");
    } catch {
      setCopyStatus("Copy unavailable");
    }
  }

  return (
    <article className="turn">
      <div className="student-message">
        <h2 className="sr-only">Your question</h2>
        <p>{turn.question}</p>
      </div>
      <div className="assistant-message">
        <div className="assistant-avatar"><BookOpen size={17} aria-hidden="true" /></div>
        <div className="message-content">
          <h2>Policy Desk{isPreview && <span className="message-status">Preview</span>}</h2>
          {turn.state === "pending" && <p className="pending">Preparing a reply…</p>}
          {turn.state === "error" && (
            <>
              <p>{turn.message}</p>
              {turn.retryable && <button className="inline-action" type="button" disabled={!onRetry} onClick={onRetry}>
                <RotateCcw size={15} aria-hidden="true" /> Retry
              </button>}
            </>
          )}
          {answer?.blocks.map((block, index) => {
            if (block.kind === "heading") return <h3 key={index}>{block.text}</h3>;
            if (block.kind === "list") return (
              <ul key={index}>{block.items.map((item, itemIndex) => <li key={itemIndex}>{item}</li>)}</ul>
            );
            return <p key={index}>{block.text}</p>;
          })}
          {(isPreview || turn.state === "error") && <Link className="inline-action" href="/sources">Browse sources</Link>}
          {answer && !isPreview && (
            <>
              {answer.citations?.length ? <CitationList citations={answer.citations} /> : answer.status === "answered" && <p className="muted">Sources were unavailable for this reply.</p>}
              <button className="inline-action" type="button" onClick={copyAnswer}><Copy size={15} aria-hidden="true" /> Copy response</button>
              <span className="copy-status" role="status">{copyStatus}</span>
            </>
          )}
        </div>
      </div>
    </article>
  );
}
