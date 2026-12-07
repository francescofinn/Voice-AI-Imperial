export type Citation = {
  id: string;
  title: string;
  section?: string;
  pageLabel?: string;
  viewerPage?: number;
  academicYear?: string;
  version?: string;
  url?: string;
  excerpt?: string;
};

export type Answer = {
  status: "preview" | "answered" | "clarify" | "unsupported";
  blocks: AnswerBlock[];
  citations?: Citation[];
};

export type AnswerBlock =
  | { kind: "paragraph" | "heading"; text: string }
  | { kind: "list"; items: string[] };

export type QuestionTurn = {
  id: string;
  question: string;
};

export type Turn = QuestionTurn & (
  | { state: "pending" }
  | { state: "error"; message: string; retryable: boolean }
  | { state: "complete"; answer: Answer }
);

export function sourceHref(value?: string): string | undefined {
  if (!value) return undefined;
  try {
    const url = new URL(value);
    return url.protocol === "https:" && !url.username && !url.password ? url.href : undefined;
  } catch {
    return undefined;
  }
}
