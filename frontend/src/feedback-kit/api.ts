// Fetch client for the feedback kit's FastAPI endpoints. Used by the widget and the hub.
//
// Requests carry the browser's session cookie (same origin) or, if `getToken` is
// given, a Bearer token. The server decides who the caller is from that; the
// visitor header only identifies people who aren't signed in.

import type {
  Announcement,
  BugReport,
  Contact,
  Conversation,
  CustomerContext,
  Faq,
  HubStats,
  Idea,
  Macro,
  Me,
  MyBug,
  NewBugPayload,
  Overview,
  SimilarBug,
} from "./types";
import { getVisitorId } from "./identity";

export interface ClientOptions {
  apiBase?: string;
  /** Return an access token if your app keeps one outside cookies. */
  getToken?: () => string | null | undefined;
}

export function createFeedbackClient(options: ClientOptions | string = {}) {
  const { apiBase = "/api/feedback", getToken } = typeof options === "string" ? { apiBase: options } : options;

  async function call<T>(path: string, init?: RequestInit): Promise<T> {
    const headers: Record<string, string> = { "Content-Type": "application/json", "X-Feedback-Visitor": getVisitorId() };
    const token = getToken?.();
    if (token) headers.Authorization = `Bearer ${token}`;
    const res = await fetch(`${apiBase}${path}`, { ...init, headers: { ...headers, ...(init?.headers ?? {}) }, credentials: "same-origin", cache: "no-store" });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      const detail = typeof body.detail === "string" ? body.detail : Array.isArray(body.detail) ? body.detail[0]?.msg : null;
      const err = new Error(detail || `Request failed with status ${res.status}`) as Error & { status?: number };
      err.status = res.status;
      throw err;
    }
    return res.json() as Promise<T>;
  }
  const post = <T>(path: string, body?: unknown) => call<T>(path, { method: "POST", body: JSON.stringify(body ?? {}) });
  const patch = <T>(path: string, body: unknown) => call<T>(path, { method: "PATCH", body: JSON.stringify(body) });
  const del = (path: string) => call<{ ok: boolean }>(path, { method: "DELETE" });
  const q = (params: Record<string, string | undefined>) => {
    const s = new URLSearchParams(Object.entries(params).filter(([, v]) => v) as [string, string][]).toString();
    return s ? `?${s}` : "";
  };

  return {
    fileUrl: (name: string) => `${apiBase}/files/${name}`,

    // Who am I (for the widget)
    me: () => call<Me>("/me"),
    claimVisitorItems: () => post<{ moved: number }>("/me/claim"),
    myBugs: () => call<MyBug[]>("/me/bugs"),
    myBug: (id: string) => call<MyBug>(`/me/bugs/${id}`),
    myConversations: () => call<Conversation[]>("/me/conversations"),
    myConversation: (id: string) => call<Conversation>(`/me/conversations/${id}`),

    // Customer actions
    createBug: (p: NewBugPayload) => post<MyBug>("/bugs", p),
    createIdea: (p: { message: string; rating?: number; pageUrl: string; contact?: Contact }) => post<Idea>("/ideas", p),
    voteIdea: (id: string) => post<Idea>(`/ideas/${id}/vote`),
    similarIdeas: (text: string) => call<Idea[]>(`/ideas/similar${q({ q: text })}`),
    listIdeas: () => call<Idea[]>("/ideas"),
    startConversation: (text: string, attachmentDataUrl?: string, contact?: Contact) => post<Conversation>("/conversations", { text, attachmentDataUrl, contact }),
    sendMessage: (id: string, text: string, attachmentDataUrl?: string) => post<Conversation>(`/conversations/${id}/messages`, { text, attachmentDataUrl }),
    rateConversation: (id: string, rating: number, comment = "") => post<Conversation>(`/conversations/${id}/rating`, { rating, comment }),
    listFaqs: (search?: string) => call<Faq[]>(`/faqs${q({ q: search })}`),
    viewFaq: (id: string) => post<Faq>(`/faqs/${id}/view`),
    faqFeedback: (id: string, helpful: boolean) => post<Faq>(`/faqs/${id}/feedback`, { helpful }),
    listAnnouncements: () => call<Announcement[]>("/announcements"),

    // Team (staff only)
    team: () => call<string[]>("/team"),
    replay: (id: string) => call<{ events: { timestamp: number }[] }>(`/replays/${id}`),
    listBugs: () => call<BugReport[]>("/bugs"),
    getBug: (id: string) => call<BugReport>(`/bugs/${id}`),
    updateBug: (id: string, body: Partial<Pick<BugReport, "status" | "priority" | "assignee" | "tags" | "title" | "duplicateOf">>) => patch<BugReport>(`/bugs/${id}`, body),
    addBugNote: (id: string, text: string) => post<BugReport>(`/bugs/${id}/notes`, { text }),
    replyToReporter: (id: string, text: string) => post<BugReport>(`/bugs/${id}/replies`, { text }),
    triage: (id: string) => post<BugReport>(`/bugs/${id}/triage`),
    autoTagBugs: () => post<{ tagged: number }>("/bugs/auto-tag"),
    similarBugs: (id: string) => call<SimilarBug[]>(`/bugs/${id}/similar`),
    updateIdea: (id: string, body: Partial<Pick<Idea, "status" | "title">>) => patch<Idea>(`/ideas/${id}`, body),
    listConversations: () => call<Conversation[]>("/conversations"),
    getConversation: (id: string) => call<Conversation>(`/conversations/${id}`),
    agentReply: (id: string, text: string) => post<Conversation>(`/conversations/${id}/replies`, { text }),
    addInternalNote: (id: string, text: string) => post<Conversation>(`/conversations/${id}/notes`, { text }),
    updateConversation: (id: string, body: Partial<Pick<Conversation, "status" | "assignee" | "tags">>) => patch<Conversation>(`/conversations/${id}`, body),
    suggestReply: (id: string) => post<{ text: string; source: string }>(`/conversations/${id}/suggest`),
    customerContext: (id: string) => call<CustomerContext>(`/conversations/${id}/context`),
    createFaq: (body: Pick<Faq, "category" | "question" | "answer">) => post<Faq>("/faqs", body),
    updateFaq: (id: string, body: Pick<Faq, "category" | "question" | "answer">) => patch<Faq>(`/faqs/${id}`, body),
    deleteFaq: (id: string) => del(`/faqs/${id}`),
    createAnnouncement: (body: Pick<Announcement, "title" | "body" | "tag">) => post<Announcement>("/announcements", body),
    deleteAnnouncement: (id: string) => del(`/announcements/${id}`),
    listMacros: () => call<Macro[]>("/macros"),
    createMacro: (body: Pick<Macro, "title" | "body">) => post<Macro>("/macros", body),
    deleteMacro: (id: string) => del(`/macros/${id}`),
    stats: () => call<HubStats>("/stats"),
    overview: () => call<Overview>("/overview"),
  };
}

export type FeedbackClient = ReturnType<typeof createFeedbackClient>;
