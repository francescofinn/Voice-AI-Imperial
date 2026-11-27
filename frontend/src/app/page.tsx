import Link from "next/link";
import { BookMarked, BookOpen, CircleDashed, ExternalLink, FileText, LibraryBig } from "lucide-react";
import { AssistantWorkspace } from "@/components/assistant-workspace";
import { sources } from "@/lib/sources";

const sourceIcons = [BookOpen, LibraryBig, FileText];

export default function Home() {
  return (
    <main className="shell dashboard" id="main-content">
      <div className="page-intro">
        <div>
          <h1>Student policy assistant</h1>
          <p>Explore Imperial’s academic policies by voice or text.</p>
        </div>
        <span className="prototype-label"><CircleDashed size={15} />Interactive prototype</span>
      </div>
      <AssistantWorkspace />
      <section className="source-preview" aria-labelledby="sources-title">
        <div className="section-heading">
          <h2 id="sources-title">Official policy sources</h2>
          <Link href="/sources" className="library-link"><BookMarked size={15} />View library</Link>
        </div>
        <div className="resource-grid">
          {sources.slice(0, 3).map((source, index) => {
            const Icon = sourceIcons[index];
            return (
              <a href={source.url} className="resource-card" key={source.url}>
                <span className="resource-icon"><Icon strokeWidth={1.6} size={21} /></span>
                <span className="resource-info"><span>{source.title}</span><small>{source.kind}</small></span>
                <ExternalLink className="external" size={14} />
              </a>
            );
          })}
        </div>
      </section>
    </main>
  );
}
