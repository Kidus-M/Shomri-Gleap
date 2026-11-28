// Shared types for the feedback kit (widget and hub). They mirror the FastAPI backend.

export type BugStatus = "open" | "in_progress" | "resolved" | "closed";
export type Priority = "low" | "medium" | "high" | "critical";
export type IdeaStatus = "new" | "planned" | "in_progress" | "done" | "declined";
export type ConversationStatus = "open" | "waiting" | "closed";

export interface Reporter {
  id: string;
  name: string;
  email?: string | null;
  /** "user" = signed in (identity from their token), "visitor" = not signed in. */
  kind?: "user" | "visitor";
  /** True when the identity came from a verified sign-in. */
  verified?: boolean;
  role?: string | null;
  title?: string | null;
}

/** Optional details a visitor can leave so the team can reply. */
export interface Contact {
  name?: string;
  email?: string;
}

/** Who the widget is talking to, as decided by the server. */
export interface Me {
  kind: "user" | "visitor";
  id: string | null;
  name: string | null;
  email: string | null;
  role: string | null;
  staff: boolean;
}

export interface ConsoleEntry {
  level: "log" | "info" | "warn" | "error" | "debug";
  message: string;
  at: number;
}

export interface NetworkEntry {
  method: string;
  url: string;
  status: number; // 0 = network failure
  durationMs: number;
  at: number;
  error?: string;
}

export interface Breadcrumb {
  kind: "click" | "navigation" | "input" | "error";
  label: string;
  at: number;
}

export interface EnvironmentInfo {
  url: string;
  pageTitle: string;
  userAgent: string;
  browser: string;
  os: string;
  viewport: string;
  screen: string;
  language: string;
  timezone: string;
  referrer: string;
}

export interface Note {
  id: string;
  author: string;
  text: string;
  at: string;
}

export interface Triage {
  summary: string;
  stepsToReproduce: string[];
  suspectedCause: string;
  suggestedPriority: Priority;
  area: string;
  source: "ai" | "fallback";
  at: string;
}

export interface BugReport {
  id: string;
  number: number;
  title: string;
  description: string;
  status: BugStatus;
  priority: Priority;
  tags: string[];
  assignee?: string | null;
  reporter: Reporter;
  screenshot?: string | null;
  replay?: string | null;
  replayDurationMs?: number | null;
  environment: EnvironmentInfo;
  customData: Record<string, string>;
  consoleLogs: ConsoleEntry[];
  networkLogs: NetworkEntry[];
  breadcrumbs: Breadcrumb[];
  notes: Note[];
  replies: Note[];
  activity: { at: string; text: string }[];
  duplicateOf?: string | null;
  triage?: Triage | null;
  /** Tags the AI (or keyword rules) added. */
  aiTags?: string[];
  tagSource?: "ai" | "fallback";
  reporterUnread: number;
  createdAt: string;
  updatedAt: string;
}

export interface SimilarBug {
  id: string;
  number: number;
  title: string;
  status: BugStatus;
  score: number;
  reason: string;
}

export interface Idea {
  id: string;
  title: string;
  message: string;
  rating?: number | null;
  status: IdeaStatus;
  pageUrl: string;
  reporter: Pick<Reporter, "name" | "kind"> & Partial<Reporter>;
  votes: number;
  voted: boolean;
  /** Only returned to staff. */
  voters?: string[];
  createdAt: string;
  updatedAt: string;
}

export interface ChatMessage {
  id: string;
  from: "user" | "ai" | "agent" | "system" | "note";
  authorName: string;
  text: string;
  at: string;
  attachment?: string | null;
}

export interface Conversation {
  id: string;
  subject: string;
  user: Reporter;
  status: ConversationStatus;
  assignee?: string | null;
  tags: string[];
  aiTags?: string[];
  rating?: { score: number; comment: string; at: string } | null;
  messages: ChatMessage[];
  unreadForAgent: number;
  unreadForUser: number;
  firstResponseAt?: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface Faq {
  id: string;
  category: string;
  question: string;
  answer: string;
  order: number;
  helpful: number;
  notHelpful: number;
  views: number;
}

export interface Announcement {
  id: string;
  title: string;
  body: string;
  tag: string;
  createdAt: string;
}

export interface Macro {
  id: string;
  title: string;
  body: string;
}

export interface CustomerContext {
  user: Reporter;
  bugs: { id: string; number: number; title: string; status: BugStatus; createdAt: string }[];
  ideas: { id: string; title: string; status: IdeaStatus; votes: number }[];
  conversations: { id: string; subject: string; status: ConversationStatus; updatedAt: string }[];
}

export interface HubStats {
  openBugs: number;
  newIdeas: number;
  unreadConversations: number;
}

export interface Overview {
  bugsByPriority: Record<Priority, number>;
  bugsByStatus: Record<BugStatus, number>;
  newBugsThisWeek: number;
  unassignedBugs: number;
  visitorReports: number;
  openConversations: number;
  waitingConversations: number;
  avgFirstResponseMinutes: number | null;
  csatAverage: number | null;
  csatCount: number;
  topFailingRequests: { path: string; bugs: number }[];
  topIdeas: { id: string; title: string; votes: number; status: IdeaStatus }[];
  topFaqs: { id: string; question: string; views: number; helpful: number; notHelpful: number }[];
}

/** A reporter's own view of their bug (no team notes or logs). */
export type MyBug = Pick<BugReport, "id" | "number" | "title" | "description" | "status" | "screenshot" | "replies" | "duplicateOf" | "reporterUnread" | "createdAt" | "updatedAt" | "reporter">;

export interface NewBugPayload {
  description: string;
  priority?: Priority;
  contact?: Contact;
  screenshotDataUrl?: string;
  replayEvents?: unknown[];
  environment: EnvironmentInfo;
  customData?: Record<string, string>;
  consoleLogs: ConsoleEntry[];
  networkLogs: NetworkEntry[];
  breadcrumbs: Breadcrumb[];
}
