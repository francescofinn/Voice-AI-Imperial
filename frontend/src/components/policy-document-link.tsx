"use client";

import Image from "next/image";
import { useEffect, useRef, useState, type MouseEvent, type ReactNode } from "react";
import { ExternalLink, RotateCcw } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { resolvePolicyDocument, type PolicyDocument } from "@/lib/policy-document";

const previewTimeout = 12000;

function Crest({ animated = false }: { animated?: boolean }) {
  return (
    <Image className={animated ? "document-crest document-crest-animated" : "document-crest"}
      src="/Imperial_logo2.png" alt="" width={820} height={999} unoptimized />
  );
}

function PdfAttempt({ href, title }: { href: string; title: string }) {
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading");
  useEffect(() => {
    if (state !== "loading") return;
    const timer = window.setTimeout(() => setState(current => current === "loading" ? "failed" : current), previewTimeout);
    return () => window.clearTimeout(timer);
  }, [state]);

  if (state === "failed") {
    return (
      <div className="document-stage document-error">
        <p role="alert">The preview could not open. Retry or open the official source using the controls above.</p>
      </div>
    );
  }

  return (
    <div className="document-stage" data-preview-state={state}>
      <iframe className="document-frame" src={href} title={title} referrerPolicy="no-referrer"
        tabIndex={state === "ready" ? 0 : -1} aria-hidden={state !== "ready"}
        onLoad={() => setState(current => current === "loading" ? "ready" : current)}
        onError={() => setState("failed")} />
      <div className="document-loader" aria-hidden="true">
        <Crest animated />
        <p>Opening policy document…</p>
      </div>
      <span className="sr-only" role="status">
        {state === "loading" ? "Opening policy document…" : "Preview frame opened. If it is blank, open the official source in a new tab."}
      </span>
    </div>
  );
}

export function PolicyDocumentLink({ document, children, className }: {
  document: PolicyDocument;
  children: ReactNode;
  className?: string;
}) {
  const link = useRef<HTMLAnchorElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const [mode, setMode] = useState<"preview" | "unsupported" | "external">();
  const [attempt, setAttempt] = useState(0);
  const destination = resolvePolicyDocument(document);
  if (!destination) return <span className={className}>{children}<span className="sr-only"> (source link unavailable)</span></span>;
  const { href, preview } = destination;

  function open(event: MouseEvent<HTMLAnchorElement>) {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (preview) {
      event.preventDefault();
      setAttempt(0);
      const lacksPdfViewer = "pdfViewerEnabled" in navigator && !navigator.pdfViewerEnabled;
      setMode(lacksPdfViewer ? "unsupported" : "preview");
    } else {
      // Let the browser follow the ordinary new-tab link within the user's click gesture.
      setMode("external");
    }
  }

  return (
    <Dialog open={mode !== undefined} onOpenChange={open => { if (!open) setMode(undefined); }}>
      <a ref={link} href={href} className={className} target="_blank" rel="noopener noreferrer"
        aria-haspopup={preview ? "dialog" : undefined} onClick={open}>
        {children}<span className="sr-only">{preview ? " (document preview)" : " (new tab)"}</span>
      </a>
      <DialogContent className={mode === "preview" ? "document-dialog document-preview-dialog" : "document-dialog document-handoff-dialog"}
        onOpenAutoFocus={event => {
          event.preventDefault();
          title.current?.focus();
        }}
        onCloseAutoFocus={event => {
          event.preventDefault();
          link.current?.focus();
        }}>
        <div className="document-toolbar">
          <DialogTitle ref={title} tabIndex={-1}>{document.title}</DialogTitle>
          <DialogDescription>
            {document.metadata && <span className="document-meta">{document.metadata}</span>}
            {mode === "preview" ? "If the preview is blank or blocked, open the official source in a new tab."
              : mode === "unsupported" ? "This browser does not provide an in-page PDF viewer."
              : "The official source opens in a new tab. Use the link below if it did not open."}
          </DialogDescription>
          <div className="document-actions">
            <a className="inline-action" href={href} target="_blank" rel="noopener noreferrer">
              Open official source <span className="sr-only">(new tab)</span><ExternalLink size={16} aria-hidden="true" />
            </a>
            {mode === "preview" && (
              <button className="inline-action" type="button" onClick={() => setAttempt(value => value + 1)}>
                <RotateCcw size={16} aria-hidden="true" /> Retry preview
              </button>
            )}
          </div>
        </div>
        {mode === "preview" ? <PdfAttempt key={attempt} href={href} title={document.title} />
          : <div className="document-handoff" aria-hidden="true"><Crest /></div>}
      </DialogContent>
    </Dialog>
  );
}
