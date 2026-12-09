import type { Answer, Citation, QuestionTurn } from "./conversation";

type AcademicScope = {
  programme?: string;
  academic_year?: string;
  entry_cohort?: string;
  study_level?: string;
};

type AnswerDecoder = (payload: unknown, turnId: string) => Answer;

export class AnswerServiceError extends Error {
  constructor(message: string, readonly retryable = false) {
    super(message);
    this.name = "AnswerServiceError";
  }
}

const backendUrl = process.env.NEXT_PUBLIC_POLICY_DESK_API_URL?.trim();
export const answersConnected = Boolean(backendUrl);

function answerEndpoint(base: string): URL {
  const invalid = "The answer service URL is invalid. Contact the Policy Desk project team.";
  let url: URL;
  try {
    url = new URL(base);
  } catch {
    throw new AnswerServiceError(invalid);
  }
  const loopback = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  if (url.username || url.password || url.search || url.hash ||
      (url.protocol !== "https:" && !(loopback && url.protocol === "http:"))) {
    throw new AnswerServiceError(invalid);
  }
  url.pathname = url.pathname.replace(/\/$/, "") + "/v1/answers";
  return url;
}

function decodeCitation(value: unknown): Citation {
  if (!value || typeof value !== "object" ||
      !("chunk_id" in value) || typeof value.chunk_id !== "string" ||
      !("title" in value) || typeof value.title !== "string") {
    throw new AnswerServiceError("The answer service returned an unreadable citation.");
  }
  return {
    id: value.chunk_id,
    title: value.title,
    section: "section" in value && typeof value.section === "string" ? value.section : undefined,
    pageLabel: "page_label" in value && typeof value.page_label === "string" ? value.page_label : undefined,
    viewerPage: "viewer_page" in value && typeof value.viewer_page === "number" ? value.viewer_page : undefined,
    academicYear: "academic_year" in value && typeof value.academic_year === "string" ? value.academic_year : undefined,
    url: "url" in value && typeof value.url === "string" ? value.url : undefined,
  };
}

export function decodeAnswer(payload: unknown, turnId: string): Answer {
  if (typeof payload === "object" && payload !== null &&
      "turn_id" in payload && payload.turn_id === turnId &&
      "status" in payload && (payload.status === "answered" || payload.status === "clarify" || payload.status === "unsupported") &&
      "text" in payload && typeof payload.text === "string" && payload.text.trim()) {
    const citations = "citations" in payload && Array.isArray(payload.citations)
      ? payload.citations.map(decodeCitation) : [];
    return { status: payload.status, blocks: [{ kind: "paragraph", text: payload.text }], citations };
  }
  throw new AnswerServiceError("The answer service returned a response this version of Policy Desk could not read.");
}

export async function requestAnswer(
  turn: QuestionTurn,
  signal: AbortSignal,
  scope?: AcademicScope,
  decode: AnswerDecoder = decodeAnswer,
): Promise<Answer> {
  if (!backendUrl) {
    return {
      status: "preview",
      blocks: [{
        kind: "paragraph",
        text: "Your question was added to this conversation. Policy answers are unavailable in this preview. You can ask a follow-up or consult the official source library.",
      }],
    };
  }

  const endpoint = answerEndpoint(backendUrl);
  const timeout = AbortSignal.timeout(30000);
  let response: Response;
  try {
    response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ turn_id: turn.id, question: turn.question, scope }),
      signal: AbortSignal.any([signal, timeout]),
      redirect: "error",
      credentials: "omit",
      cache: "no-store",
    });
    if (response.ok) return decode(await response.json(), turn.id);
  } catch (error) {
    if (signal.aborted || error instanceof AnswerServiceError) throw error;
    if (timeout.aborted) throw new AnswerServiceError("The answer service took too long to respond. Try again.", true);
    if (error instanceof SyntaxError) throw new AnswerServiceError("The answer service returned an unreadable reply.");
    throw new AnswerServiceError("Could not reach the answer service. Check your connection and try again.", true);
  }

  if (response.status === 401 || response.status === 403) {
    throw new AnswerServiceError("This deployment requires access to the Policy Desk pilot.");
  }
  if (response.status === 422) {
    throw new AnswerServiceError("The answer service rejected this question. Edit it and send it again.");
  }
  if (response.status === 409) {
    throw new AnswerServiceError("This question conflicts with an existing turn. Send it as a new question.");
  }
  if (response.status === 429) {
    throw new AnswerServiceError("The answer service is busy. Wait a moment and retry.", true);
  }
  if (response.status >= 500) {
    throw new AnswerServiceError("Policy answers are temporarily unavailable. You can retry or browse the official sources.", true);
  }
  throw new AnswerServiceError("The answer service could not complete this request.");
}
