import type { Metadata } from "next";
import { BookOpen, ExternalLink, FileText } from "lucide-react";
import { sources } from "@/lib/sources";

export const metadata: Metadata = {
  title: "Source library",
};

export default function SourceLibraryPage() {
  return (
    <main id="main-content" className="shell library-page">
      <h1>Source library</h1>
      <p className="library-intro">
        Open Imperial’s official policies and student guidance. Check the
        programme and entry year on each document to find the rules that apply
        to you.
      </p>

      <ul className="library-list">
        {sources.map((source) => {
          const Icon = source.kind.startsWith("PDF") ? FileText : BookOpen;
          return (
            <li key={source.url}>
              <a href={source.url} className="library-item">
                <span className="library-icon" aria-hidden="true">
                  <Icon size={22} strokeWidth={1.6} />
                </span>
                <div className="library-content">
                  <h2>{source.title}</h2>
                  <p>{source.description}</p>
                  <span className="library-meta">
                    {source.kind} · {source.scope}
                  </span>
                </div>
                <ExternalLink size={18} className="library-external" aria-hidden="true" />
              </a>
            </li>
          );
        })}
      </ul>
    </main>
  );
}
