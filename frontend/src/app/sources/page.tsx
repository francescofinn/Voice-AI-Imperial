import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, BookOpen, ExternalLink, FileText, Maximize2 } from "lucide-react";
import { PolicyDocumentLink } from "@/components/policy-document-link";
import { sources } from "@/lib/sources";

export const metadata: Metadata = { title: "Source library" };

export default function SourceLibraryPage() {
  return (
    <main id="main-content" tabIndex={-1} className="library-page">
      <Link className="browse-link" href="/"><ArrowLeft size={16} aria-hidden="true" /> Back to assistant</Link>
      <h1>Source library</h1>
      <p className="library-intro">
        Find Imperial’s official policies, regulations and student guidance. Check the
        programme and entry year on each document to find the rules that apply to you.
      </p>
      <ul className="library-list">
        {sources.map(source => {
          const isPdf = source.kind.startsWith("PDF");
          const Icon = isPdf ? FileText : BookOpen;
          const OpenIcon = isPdf ? Maximize2 : ExternalLink;
          return (
            <li key={source.url}>
              <PolicyDocumentLink className="library-item" document={{
                title: source.title, url: source.url, metadata: `${source.kind} · ${source.scope}`,
              }}>
                <span className="library-icon"><Icon size={21} strokeWidth={1.7} aria-hidden="true" /></span>
                <div className="library-content">
                  <h2>{source.title}</h2>
                  <p>{source.description}</p>
                  <span className="library-meta">{source.kind} · {source.scope}</span>
                </div>
                <OpenIcon size={17} className="library-external" aria-hidden="true" />
              </PolicyDocumentLink>
            </li>
          );
        })}
      </ul>
    </main>
  );
}
