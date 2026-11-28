<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import {
  ArrowLeft, Bug, Camera, ChevronRight, CircleCheck, FileQuestion, ImagePlus, Lightbulb, Megaphone, MessageCircle,
  Pencil, Search, Send, Sparkles, ThumbsDown, ThumbsUp, X, ClipboardList,
} from "lucide-vue-next";
import "./widget.css";
import type { Announcement, Contact, Conversation, Faq, Idea, Me, MyBug, Priority } from "../types";
import { IDENTITY_EVENT } from "../identity";
import { createFeedbackClient } from "../api";
import { KIT_IGNORE_CLASS, getCaptureSnapshot, installCapture } from "../capture";
import { blobToDataUrl, capturePage, readClipboardImage } from "../screenshot";
import AnnotationEditor from "./AnnotationEditor.vue";
import { OPEN_EVENT, type OpenView } from "./open";

type View = OpenView | "faq" | "thread" | "report" | "done";

const props = withDefaults(
  defineProps<{
    apiBase?: string;
    /** Only if your app keeps its access token outside cookies: return it here. */
    getToken?: () => string | null | undefined;
    /** Shown in the panel header, e.g. "Shomri support". */
    teamName?: string;
    /** Record a rolling rrweb session replay. */
    recordSession?: boolean;
    /** Ask "Report a bug?" when the user presses Print Screen or pastes an image. */
    detectScreenshots?: boolean;
    /** Extra facts attached to every bug report, e.g. app version or plan. */
    customData?: Record<string, string>;
  }>(),
  { apiBase: "/api/feedback", teamName: "Support", recordSession: true, detectScreenshots: true, customData: () => ({}) },
);

const client = createFeedbackClient({ apiBase: props.apiBase, getToken: props.getToken });

// Who is using the widget comes from the server (session token), never from props.
const me = ref<Me | null>(null);
const isVisitor = computed(() => me.value?.kind !== "user");
const firstName = computed(() => me.value?.name?.split(" ")[0] ?? "");
// Visitors can leave a name and email so the team can reply. Remembered in this browser.
const contact = ref<Contact>({ name: "", email: "" });
const contactPayload = () => (isVisitor.value && (contact.value.name || contact.value.email) ? { ...contact.value } : undefined);
function rememberContact() {
  try { localStorage.setItem("fk-contact", JSON.stringify(contact.value)); } catch { /* storage blocked */ }
}

const open = ref(false);
const view = ref<View>("home");
const history: View[] = [];
const busy = ref(false);
const error = ref<string | null>(null);
const done = ref<{ title: string; body: string } | null>(null);

// Help content
const faqs = ref<Faq[]>([]);
const faqQuery = ref("");
const faqResults = ref<Faq[] | null>(null);
const activeFaq = ref<Faq | null>(null);
const faqVoted = ref<"yes" | "no" | null>(null);
const news = ref<Announcement[]>([]);
const newsSeen = ref<string | null>(null);

// Bug form
const description = ref("");
const severity = ref<Priority>("medium");
const rawShot = ref<string | null>(null);
const shot = ref<string | null>(null);
const capturing = ref(false);

// Ideas
const idea = ref("");
const rating = ref<number | undefined>();
const popularIdeas = ref<Idea[]>([]);
const similarIdeas = ref<Idea[]>([]);

// Support
const conversations = ref<Conversation[]>([]);
const active = ref<Conversation | null>(null);
const composing = ref(false);
const draft = ref("");
const attachment = ref<string | null>(null);
const csatScore = ref<number | null>(null);
const csatComment = ref("");
const threadEnd = ref<HTMLDivElement | null>(null);
const fileInput = ref<HTMLInputElement | null>(null);

// My reports
const myBugs = ref<MyBug[]>([]);
const activeBug = ref<MyBug | null>(null);

// Screenshot prompt
const prompt = ref<{ image: string | null } | null>(null);

const unreadChats = computed(() => conversations.value.reduce((n, c) => n + c.unreadForUser, 0));
const reportUpdates = computed(() => myBugs.value.reduce((n, b) => n + b.reporterUnread, 0));
const hasNews = computed(() => !!news.value[0] && news.value[0].id !== newsSeen.value);
const launcherCount = computed(() => unreadChats.value + reportUpdates.value);
const topFaqs = computed(() => [...faqs.value].sort((a, b) => b.views - a.views || a.order - b.order).slice(0, 4));
const faqGroups = computed(() => {
  const groups: Record<string, Faq[]> = {};
  for (const f of faqs.value) (groups[f.category] ??= []).push(f);
  return Object.entries(groups);
});
const compact = computed(() => view.value === "home" || view.value === "done");

const SEVERITY: { value: Priority; label: string; hint: string }[] = [
  { value: "low", label: "Minor", hint: "Looks off, but I can work" },
  { value: "medium", label: "Annoying", hint: "Slows me down" },
  { value: "high", label: "Blocking", hint: "I can't finish my task" },
];
const STATUS_TEXT: Record<string, string> = { open: "Received", in_progress: "Being fixed", resolved: "Fixed", closed: "Closed" };
const IDEA_STATUS: Record<string, string> = { new: "Under review", planned: "Planned", in_progress: "In progress", done: "Shipped", declined: "Not planned" };

function timeAgo(iso: string) {
  const s = Math.max(1, Math.round((Date.now() - new Date(iso).getTime()) / 1000));
  if (s < 60) return "just now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h} h ago`;
  return new Date(iso).toLocaleDateString();
}

function go(v: View, remember = true) {
  if (remember && v !== view.value) history.push(view.value);
  error.value = null;
  view.value = v;
}
function back() {
  error.value = null;
  view.value = history.pop() ?? "home";
}
function home() {
  history.length = 0;
  go("home", false);
}

// --- data loading ---------------------------------------------------------
async function refreshConversations() {
  try {
    conversations.value = await client.myConversations();
  } catch { /* keep last list */ }
}
async function refreshBugs() {
  try {
    myBugs.value = await client.myBugs();
  } catch { /* keep last list */ }
}
async function loadHelp() {
  try {
    [faqs.value, news.value] = await Promise.all([client.listFaqs(), client.listAnnouncements()]);
  } catch { /* help content is optional */ }
}

async function loadMe() {
  const before = me.value;
  try {
    me.value = await client.me();
  } catch {
    me.value = { kind: "visitor", id: null, name: null, email: null, role: null, staff: false };
  }
  // Someone just signed in: move what they sent as a visitor onto their account.
  if (me.value.kind === "user" && before?.kind !== "user") {
    try { await client.claimVisitorItems(); } catch { /* nothing to move */ }
  }
  refreshConversations();
  refreshBugs();
}
async function onIdentityChanged() {
  active.value = null;
  activeBug.value = null;
  if (["thread", "report"].includes(view.value)) home();
  await loadMe();
}

let poll: ReturnType<typeof setInterval> | undefined;
let threadPoll: ReturnType<typeof setInterval> | undefined;

onMounted(() => {
  installCapture({ apiBase: props.apiBase, recordSession: props.recordSession });
  try { newsSeen.value = localStorage.getItem("fk-news-seen"); } catch { /* storage blocked */ }
  try { Object.assign(contact.value, JSON.parse(localStorage.getItem("fk-contact") || "{}")); } catch { /* none saved */ }
  loadHelp();
  loadMe();
  poll = setInterval(() => { refreshConversations(); refreshBugs(); }, 20_000);
  window.addEventListener(OPEN_EVENT, onOpenEvent);
  window.addEventListener(IDENTITY_EVENT, onIdentityChanged);
  window.addEventListener("keyup", onKeyUp);
  window.addEventListener("paste", onPaste);
});
onBeforeUnmount(() => {
  clearInterval(poll);
  clearInterval(threadPoll);
  window.removeEventListener(OPEN_EVENT, onOpenEvent);
  window.removeEventListener(IDENTITY_EVENT, onIdentityChanged);
  window.removeEventListener("keyup", onKeyUp);
  window.removeEventListener("paste", onPaste);
});

function onOpenEvent(e: Event) {
  const v = ((e as CustomEvent).detail?.view ?? "home") as View;
  open.value = true;
  history.length = 0;
  go(v, false);
  if (v === "idea") loadIdeas();
}

watch([open, view, () => active.value?.id], () => {
  clearInterval(threadPoll);
  if (open.value && view.value === "thread" && active.value) {
    threadPoll = setInterval(async () => {
      if (!active.value) return;
      try { active.value = await client.myConversation(active.value.id); } catch { /* retry next tick */ }
    }, 4000);
  }
});
watch(() => active.value?.messages.length, async () => {
  await nextTick();
  threadEnd.value?.scrollIntoView({ block: "end" });
});

// --- common questions -----------------------------------------------------
let faqTimer: ReturnType<typeof setTimeout> | undefined;
watch(faqQuery, (q) => {
  clearTimeout(faqTimer);
  if (!q.trim()) { faqResults.value = null; return; }
  faqTimer = setTimeout(async () => {
    try { faqResults.value = await client.listFaqs(q); } catch { faqResults.value = []; }
  }, 200);
});

function openFaq(f: Faq) {
  activeFaq.value = f;
  faqVoted.value = null;
  go("faq");
  client.viewFaq(f.id).then((u) => { f.views = u.views; }).catch(() => {});
}
function voteFaq(helpful: boolean) {
  if (!activeFaq.value || faqVoted.value) return;
  faqVoted.value = helpful ? "yes" : "no";
  client.faqFeedback(activeFaq.value.id, helpful).catch(() => {});
}
function askAboutFaq() {
  composing.value = true;
  active.value = null;
  draft.value = activeFaq.value ? `About “${activeFaq.value.question}”: ` : "";
  go("thread");
}
function openNews() {
  go("news");
  if (news.value[0]) {
    newsSeen.value = news.value[0].id;
    try { localStorage.setItem("fk-news-seen", news.value[0].id); } catch { /* storage blocked */ }
  }
}

// --- screenshots ------------------------------------------------------------
function isEditable(el: EventTarget | null) {
  return el instanceof HTMLElement && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName));
}
function onKeyUp(e: KeyboardEvent) {
  if (!props.detectScreenshots || e.key !== "PrintScreen") return;
  setTimeout(async () => { prompt.value = { image: await readClipboardImage() }; }, 350);
}
async function onPaste(e: ClipboardEvent) {
  const file = Array.from(e.clipboardData?.files ?? []).find((f) => f.type.startsWith("image/"));
  if (!file) return;
  const insideWidget = e.target instanceof Element && e.target.closest(`.${KIT_IGNORE_CLASS}`);
  if (isEditable(e.target) && !insideWidget) return;
  if (!insideWidget && !props.detectScreenshots) return;
  e.preventDefault();
  const image = await blobToDataUrl(file);
  if (insideWidget && view.value === "thread") attachment.value = image;
  else if (insideWidget && view.value === "bug") rawShot.value = image;
  else prompt.value = { image };
}
async function takeScreenshot() {
  capturing.value = true;
  error.value = null;
  try {
    rawShot.value = await capturePage();
  } catch (err) {
    console.warn("[feedback-kit] screenshot failed", err);
    error.value = "We couldn't capture this page. You can paste a screenshot with Ctrl+V instead.";
  } finally {
    capturing.value = false;
  }
}
async function acceptPrompt() {
  const image = prompt.value?.image;
  prompt.value = null;
  open.value = true;
  go("bug");
  if (image) rawShot.value = image;
  else await takeScreenshot();
}
function onEditorDone(img: string) {
  shot.value = img;
  rawShot.value = null;
  open.value = true;
  if (view.value !== "bug") go("bug");
}

// --- bug report ---------------------------------------------------------------
async function submitBug() {
  if (description.value.trim().length < 5) {
    error.value = "Tell us what went wrong in a few words.";
    return;
  }
  busy.value = true;
  error.value = null;
  try {
    const bug = await client.createBug({
      description: description.value.trim(),
      priority: severity.value,
      contact: contactPayload(),
      screenshotDataUrl: shot.value ?? undefined,
      customData: props.customData,
      ...getCaptureSnapshot(),
    });
    rememberContact();
    description.value = "";
    severity.value = "medium";
    shot.value = null;
    refreshBugs();
    done.value = {
      title: "Bug reported",
      body: `We logged it as BUG-${bug.number} with ${bug.screenshot ? "your screenshot, " : ""}the last minute of activity and technical details. Follow its progress under My reports.`,
    };
    go("done", false);
  } catch (err) {
    error.value = err instanceof Error ? err.message : "Sending failed. Try again.";
  } finally {
    busy.value = false;
  }
}

// --- ideas ----------------------------------------------------------------------
async function loadIdeas() {
  try { popularIdeas.value = (await client.listIdeas()).filter((i) => i.status !== "declined").slice(0, 6); } catch { /* optional */ }
}
let ideaTimer: ReturnType<typeof setTimeout> | undefined;
watch(idea, (text) => {
  clearTimeout(ideaTimer);
  if (text.trim().length < 8) { similarIdeas.value = []; return; }
  ideaTimer = setTimeout(async () => {
    try { similarIdeas.value = await client.similarIdeas(text); } catch { similarIdeas.value = []; }
  }, 350);
});
async function vote(i: Idea) {
  const updated = await client.voteIdea(i.id);
  for (const list of [popularIdeas, similarIdeas]) {
    list.value = list.value.map((x) => (x.id === updated.id ? updated : x));
  }
}
const voted = (i: Idea) => i.voted;
async function submitIdea() {
  if (idea.value.trim().length < 3) {
    error.value = "Write a sentence or two so we know what you mean.";
    return;
  }
  busy.value = true;
  error.value = null;
  try {
    await client.createIdea({ message: idea.value.trim(), rating: rating.value, pageUrl: window.location.href, contact: contactPayload() });
    rememberContact();
    idea.value = "";
    rating.value = undefined;
    done.value = { title: "Feedback sent", body: "Thanks for sharing. Our product team reads every note, and others can now vote for your idea." };
    go("done", false);
  } catch (err) {
    error.value = err instanceof Error ? err.message : "Sending failed. Try again.";
  } finally {
    busy.value = false;
  }
}

// --- support chat -----------------------------------------------------------------
function newThread() {
  composing.value = true;
  active.value = null;
  draft.value = "";
  attachment.value = null;
  go("thread");
}
async function openThread(c: Conversation) {
  composing.value = false;
  active.value = c;
  csatScore.value = null;
  csatComment.value = "";
  go("thread");
  try {
    active.value = await client.myConversation(c.id);
    refreshConversations();
  } catch { /* shows cached copy */ }
}
async function pickFile(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0];
  if (file?.type.startsWith("image/")) attachment.value = await blobToDataUrl(file);
  (e.target as HTMLInputElement).value = "";
}
async function sendChat() {
  const text = draft.value.trim();
  if (!text && !attachment.value) return;
  busy.value = true;
  error.value = null;
  try {
    const img = attachment.value ?? undefined;
    active.value = active.value && !composing.value
      ? await client.sendMessage(active.value.id, text, img)
      : await client.startConversation(text, img, contactPayload());
    rememberContact();
    draft.value = "";
    attachment.value = null;
    composing.value = false;
    refreshConversations();
  } catch (err) {
    error.value = err instanceof Error ? err.message : "Message not sent. Try again.";
  } finally {
    busy.value = false;
  }
}
async function submitRating() {
  if (!active.value || !csatScore.value) return;
  active.value = await client.rateConversation(active.value.id, csatScore.value, csatComment.value);
}
function onComposerKey(e: KeyboardEvent) {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendChat();
  }
}

// --- my reports -------------------------------------------------------------------
async function openReport(b: MyBug) {
  activeBug.value = b;
  go("report");
  try {
    activeBug.value = await client.myBug(b.id);
    refreshBugs();
  } catch { /* cached */ }
}

function toggle() {
  open.value = !open.value;
  if (open.value) {
    refreshConversations();
    refreshBugs();
  }
}
</script>

<template>
  <div :class="['fk-root', KIT_IGNORE_CLASS]">
    <div v-if="prompt && !rawShot" class="fk-toast" role="alertdialog" aria-label="Report a bug with your screenshot">
      <img v-if="prompt.image" :src="prompt.image" alt="" class="fk-toast-thumb" />
      <Camera v-else :size="20" />
      <div class="fk-toast-text">
        <strong>Took a screenshot?</strong>
        <span>If something looks broken, report it and mark the spot.</span>
      </div>
      <div class="fk-toast-actions">
        <button type="button" class="fk-btn fk-btn-primary fk-btn-sm" @click="acceptPrompt">Report a bug</button>
        <button type="button" class="fk-btn fk-btn-ghost fk-btn-sm" @click="prompt = null">Not now</button>
      </div>
    </div>

    <section v-if="open" :class="['fk-panel', { 'fk-panel-compact': compact }]" :aria-label="`${teamName} panel`">
      <!-- Header for every view except home -->
      <div v-if="view !== 'home'" class="fk-head">
        <button v-if="view !== 'done'" type="button" class="fk-icon-btn" aria-label="Back" @click="back"><ArrowLeft :size="18" /></button>
        <span v-else class="fk-head-spacer" />
        <h2 class="fk-head-title">
          {{
            {
              help: "Common questions", faq: activeFaq?.category ?? "Answer", bug: "Report a problem", idea: "Share feedback",
              support: "Contact support", thread: composing ? "New message" : active?.subject ?? "Conversation",
              reports: "My reports", report: activeBug ? `BUG-${activeBug.number}` : "Report", news: "What's new", done: done?.title ?? "Thanks",
            }[view as string]
          }}
        </h2>
        <button type="button" class="fk-icon-btn" aria-label="Close" @click="open = false"><X :size="18" /></button>
      </div>

      <!-- Home -->
      <div v-if="view === 'home'" class="fk-home">
        <div class="fk-hero">
          <div class="fk-hero-top">
            <span class="fk-hero-team">{{ teamName }}</span>
            <button type="button" class="fk-icon-btn fk-icon-btn-light" aria-label="Close" @click="open = false"><X :size="18" /></button>
          </div>
          <p class="fk-hero-hi">{{ firstName ? `Hi ${firstName}, how can we help?` : "Hi there, how can we help?" }}</p>
          <label class="fk-search">
            <Search :size="16" />
            <span class="fk-sr">Search common questions</span>
            <input v-model="faqQuery" placeholder="Search common questions" @focus="go('help')" />
          </label>
        </div>
        <div class="fk-menu">
          <div v-if="topFaqs.length" class="fk-card">
            <div class="fk-card-head">
              <strong>Common questions</strong>
              <button type="button" class="fk-link" @click="go('help')">See all</button>
            </div>
            <button v-for="f in topFaqs" :key="f.id" type="button" class="fk-faq-row" @click="openFaq(f)">
              <span>{{ f.question }}</span>
              <ChevronRight :size="16" class="fk-menu-chev" />
            </button>
          </div>
          <button type="button" class="fk-menu-item" @click="go('bug')">
            <span class="fk-menu-icon fk-tone-bug"><Bug :size="18" /></span>
            <span class="fk-menu-text"><strong>Report a problem</strong><span>Something broke or looks wrong</span></span>
            <ChevronRight :size="18" class="fk-menu-chev" />
          </button>
          <button type="button" class="fk-menu-item" @click="go('idea'); loadIdeas()">
            <span class="fk-menu-icon fk-tone-idea"><Lightbulb :size="18" /></span>
            <span class="fk-menu-text"><strong>Share feedback</strong><span>Suggest ideas and vote on others</span></span>
            <ChevronRight :size="18" class="fk-menu-chev" />
          </button>
          <button type="button" class="fk-menu-item" @click="go('support'); refreshConversations()">
            <span class="fk-menu-icon fk-tone-chat"><MessageCircle :size="18" /></span>
            <span class="fk-menu-text">
              <strong>Contact support</strong>
              <span>{{ conversations.length ? `${conversations.length} conversation${conversations.length > 1 ? "s" : ""}` : "Send us a message" }}</span>
            </span>
            <span v-if="unreadChats" class="fk-badge">{{ unreadChats }}</span>
            <ChevronRight :size="18" class="fk-menu-chev" />
          </button>
          <button v-if="myBugs.length" type="button" class="fk-menu-item" @click="go('reports')">
            <span class="fk-menu-icon fk-tone-neutral"><ClipboardList :size="18" /></span>
            <span class="fk-menu-text"><strong>My reports</strong><span>Track the problems you've reported</span></span>
            <span v-if="reportUpdates" class="fk-badge">{{ reportUpdates }}</span>
            <ChevronRight :size="18" class="fk-menu-chev" />
          </button>
          <button v-if="news.length" type="button" class="fk-news-card" @click="openNews">
            <Megaphone :size="16" />
            <span class="fk-menu-text"><strong>{{ news[0].title }}</strong><span>What's new · {{ timeAgo(news[0].createdAt) }}</span></span>
            <span v-if="hasNews" class="fk-dot" aria-label="New" />
          </button>
        </div>
        <p class="fk-foot">Tip: press Print Screen or paste a screenshot to report a bug fast.</p>
      </div>

      <!-- Common questions -->
      <div v-else-if="view === 'help'" class="fk-scroll">
        <label class="fk-search fk-search-light">
          <Search :size="16" />
          <span class="fk-sr">Search common questions</span>
          <input v-model="faqQuery" placeholder="Search, e.g. export or password" autofocus />
        </label>
        <template v-if="faqResults">
          <p v-if="!faqResults.length" class="fk-empty fk-gap">
            No matching questions. <button type="button" class="fk-link" @click="askAboutFaq">Ask our team instead</button>
          </p>
          <button v-for="f in faqResults" :key="f.id" type="button" class="fk-faq-row fk-faq-boxed" @click="openFaq(f)">
            <span><strong>{{ f.question }}</strong><small>{{ f.category }}</small></span>
            <ChevronRight :size="16" class="fk-menu-chev" />
          </button>
        </template>
        <template v-else>
          <section v-for="[category, items] in faqGroups" :key="category" class="fk-gap">
            <h3 class="fk-label">{{ category }}</h3>
            <button v-for="f in items" :key="f.id" type="button" class="fk-faq-row fk-faq-boxed" @click="openFaq(f)">
              <span>{{ f.question }}</span>
              <ChevronRight :size="16" class="fk-menu-chev" />
            </button>
          </section>
        </template>
      </div>

      <div v-else-if="view === 'faq' && activeFaq" class="fk-scroll">
        <h3 class="fk-answer-q">{{ activeFaq.question }}</h3>
        <p class="fk-answer">{{ activeFaq.answer }}</p>
        <div class="fk-helpful">
          <template v-if="!faqVoted">
            <span>Did this answer your question?</span>
            <button type="button" class="fk-btn fk-btn-ghost fk-btn-sm" @click="voteFaq(true)"><ThumbsUp :size="14" /> Yes</button>
            <button type="button" class="fk-btn fk-btn-ghost fk-btn-sm" @click="voteFaq(false)"><ThumbsDown :size="14" /> No</button>
          </template>
          <span v-else-if="faqVoted === 'yes'"><CircleCheck :size="14" /> Glad it helped.</span>
          <span v-else>Thanks. Our team can help directly:</span>
        </div>
        <div class="fk-still">
          <strong>Still need help?</strong>
          <div class="fk-still-actions">
            <button type="button" class="fk-btn fk-btn-primary fk-btn-sm" @click="askAboutFaq"><MessageCircle :size="14" /> Message us</button>
            <button type="button" class="fk-btn fk-btn-ghost fk-btn-sm" @click="go('bug')"><Bug :size="14" /> Report a problem</button>
          </div>
        </div>
      </div>

      <!-- Bug report -->
      <form v-else-if="view === 'bug'" class="fk-body" @submit.prevent="submitBug">
        <div class="fk-scroll">
          <label class="fk-label" for="fk-desc">What went wrong?</label>
          <textarea
            id="fk-desc"
            v-model="description"
            class="fk-input fk-textarea"
            placeholder="For example: I clicked Export on the Orders page and nothing downloaded."
            rows="5"
            required
            autofocus
          />
          <fieldset class="fk-fieldset">
            <legend class="fk-label">How much does it affect you?</legend>
            <div class="fk-segment">
              <button
                v-for="s in SEVERITY"
                :key="s.value"
                type="button"
                class="fk-segment-btn"
                :aria-pressed="severity === s.value"
                :title="s.hint"
                @click="severity = s.value"
              >{{ s.label }}</button>
            </div>
          </fieldset>
          <div class="fk-label">Screenshot <span class="fk-optional">optional</span></div>
          <div v-if="shot" class="fk-shot">
            <img :src="shot" alt="Your marked-up screenshot" />
            <div class="fk-shot-actions">
              <button type="button" class="fk-btn fk-btn-ghost fk-btn-sm" @click="rawShot = shot"><Pencil :size="14" /> Mark up</button>
              <button type="button" class="fk-btn fk-btn-ghost fk-btn-sm" @click="shot = null">Remove</button>
            </div>
          </div>
          <button v-else type="button" class="fk-capture" :disabled="capturing" @click="takeScreenshot">
            <Camera :size="18" />
            <span>
              <strong>{{ capturing ? "Capturing the page…" : "Capture this page" }}</strong>
              <span>Then circle or draw on the problem. You can also paste an image.</span>
            </span>
          </button>

          <fieldset v-if="isVisitor" class="fk-fieldset fk-contact">
            <legend class="fk-label">Your details <span class="fk-optional">optional</span></legend>
            <p class="fk-note fk-note-tight">You're not signed in. Leave your email if you'd like us to follow up.</p>
            <div class="fk-contact-grid">
              <input v-model="contact.name" class="fk-input" autocomplete="name" placeholder="Name" aria-label="Your name" />
              <input v-model="contact.email" class="fk-input" type="email" autocomplete="email" placeholder="Email" aria-label="Your email" />
            </div>
          </fieldset>
          <p class="fk-note">
            We also attach a replay of your last minute on this page, plus console and network logs, so the team can see what happened. Password fields are never recorded.
          </p>
          <p v-if="error" class="fk-error" role="alert">{{ error }}</p>
        </div>
        <div class="fk-actions">
          <button type="submit" class="fk-btn fk-btn-primary fk-btn-block" :disabled="busy">{{ busy ? "Sending…" : "Send bug report" }}</button>
        </div>
      </form>

      <!-- Ideas -->
      <form v-else-if="view === 'idea'" class="fk-body" @submit.prevent="submitIdea">
        <div class="fk-scroll">
          <p class="fk-lead">We'd love to hear your ideas. Tell us what you think, or what we could improve.</p>
          <fieldset class="fk-fieldset">
            <legend class="fk-label">How is it going so far? <span class="fk-optional">optional</span></legend>
            <div class="fk-rating">
              <button
                v-for="(label, i) in ['Frustrating', 'Not great', 'Okay', 'Good', 'Love it']"
                :key="label"
                type="button"
                class="fk-rating-btn"
                :aria-pressed="rating === i + 1"
                @click="rating = rating === i + 1 ? undefined : i + 1"
              >
                <span class="fk-rating-num">{{ i + 1 }}</span>
                <span class="fk-rating-label">{{ label }}</span>
              </button>
            </div>
          </fieldset>
          <label class="fk-label" for="fk-idea">Your idea or feedback</label>
          <textarea id="fk-idea" v-model="idea" class="fk-input fk-textarea" placeholder="It would help if the Orders table could be filtered by region…" rows="5" />

          <fieldset v-if="isVisitor" class="fk-fieldset fk-contact">
            <legend class="fk-label">Your details <span class="fk-optional">optional</span></legend>
            <p class="fk-note fk-note-tight">You're not signed in. Leave your email if you'd like us to follow up.</p>
            <div class="fk-contact-grid">
              <input v-model="contact.name" class="fk-input" autocomplete="name" placeholder="Name" aria-label="Your name" />
              <input v-model="contact.email" class="fk-input" type="email" autocomplete="email" placeholder="Email" aria-label="Your email" />
            </div>
          </fieldset>
          <div v-if="similarIdeas.length" class="fk-similar">
            <strong>Is it one of these? Vote instead of posting it twice.</strong>
            <div v-for="i in similarIdeas" :key="i.id" class="fk-idea-row">
              <button type="button" class="fk-vote" :aria-pressed="voted(i)" :aria-label="`Vote for ${i.title}`" @click="vote(i)">▲ {{ i.votes }}</button>
              <span class="fk-idea-text"><span>{{ i.title }}</span><small>{{ IDEA_STATUS[i.status] }}</small></span>
            </div>
          </div>
          <p v-if="error" class="fk-error" role="alert">{{ error }}</p>
          <div v-if="popularIdeas.length && !similarIdeas.length" class="fk-gap">
            <h3 class="fk-label">Popular ideas</h3>
            <div v-for="i in popularIdeas" :key="i.id" class="fk-idea-row">
              <button type="button" class="fk-vote" :aria-pressed="voted(i)" :aria-label="`Vote for ${i.title}`" @click="vote(i)">▲ {{ i.votes }}</button>
              <span class="fk-idea-text"><span>{{ i.title }}</span><small :data-status="i.status">{{ IDEA_STATUS[i.status] }}</small></span>
            </div>
          </div>
        </div>
        <div class="fk-actions">
          <button type="submit" class="fk-btn fk-btn-primary fk-btn-block" :disabled="busy">{{ busy ? "Sending…" : "Send feedback" }}</button>
        </div>
      </form>

      <!-- Support list -->
      <div v-else-if="view === 'support'" class="fk-scroll">
        <button type="button" class="fk-btn fk-btn-primary fk-btn-block" @click="newThread"><Send :size="16" /> Send us a message</button>
        <div class="fk-label fk-label-gap">Your conversations</div>
        <p v-if="!conversations.length" class="fk-empty">No conversations yet. Messages you send will be kept here.</p>
        <ul v-else class="fk-threads">
          <li v-for="c in conversations" :key="c.id">
            <button type="button" class="fk-thread" @click="openThread(c)">
              <span class="fk-thread-main">
                <strong>{{ c.subject }}</strong>
                <span class="fk-thread-preview">
                  {{ (() => { const m = c.messages.filter((x) => x.from !== 'system' && x.from !== 'note').at(-1); return m ? `${m.from === 'user' ? 'You: ' : ''}${m.text || 'Image'}` : ''; })() }}
                </span>
              </span>
              <span class="fk-thread-meta">
                <span>{{ timeAgo(c.updatedAt) }}</span>
                <span v-if="c.unreadForUser" class="fk-badge">{{ c.unreadForUser }}</span>
                <span v-else-if="c.status === 'closed'" class="fk-pill">Closed</span>
              </span>
            </button>
          </li>
        </ul>
      </div>

      <!-- Chat thread -->
      <form v-else-if="view === 'thread'" class="fk-body" @submit.prevent="sendChat">
        <div class="fk-scroll fk-chat">
          <div v-if="composing" class="fk-msg fk-msg-them">
            <span class="fk-msg-author"><Sparkles :size="12" /> {{ teamName }} assistant</span>
            <p>Hi{{ firstName ? ` ${firstName}` : "" }}. Ask anything about the portal. I'll answer right away if I can, and a teammate will follow up on anything I can't solve.</p>
          </div>
          <template v-for="m in active?.messages ?? []" :key="m.id">
            <p v-if="m.from === 'system'" class="fk-msg-system">{{ m.text }}</p>
            <div v-else-if="m.from !== 'note'" :class="['fk-msg', m.from === 'user' ? 'fk-msg-me' : 'fk-msg-them']">
              <span v-if="m.from !== 'user'" class="fk-msg-author"><Sparkles v-if="m.from === 'ai'" :size="12" /> {{ m.authorName }}</span>
              <a v-if="m.attachment" :href="client.fileUrl(m.attachment)" target="_blank" rel="noreferrer">
                <img :src="client.fileUrl(m.attachment)" alt="Attached image" class="fk-msg-img" />
              </a>
              <p v-if="m.text">{{ m.text }}</p>
              <time class="fk-msg-time">{{ timeAgo(m.at) }}</time>
            </div>
          </template>
          <div v-if="composing && isVisitor" class="fk-contact fk-contact-chat">
            <p class="fk-note fk-note-tight">You're not signed in. Leave your email so we can reply even if you close this page.</p>
            <div class="fk-contact-grid">
              <input v-model="contact.name" class="fk-input" autocomplete="name" placeholder="Name (optional)" aria-label="Your name" />
              <input v-model="contact.email" class="fk-input" type="email" autocomplete="email" placeholder="Email (optional)" aria-label="Your email" />
            </div>
          </div>
          <div v-if="busy" class="fk-typing" aria-label="Assistant is replying"><span /><span /><span /></div>
          <div v-if="active?.status === 'closed' && !composing" class="fk-csat">
            <template v-if="active.rating">
              <CircleCheck :size="16" /> You rated this conversation {{ active.rating.score }}/5. Thank you!
            </template>
            <template v-else>
              <strong>How did we do?</strong>
              <div class="fk-csat-scale">
                <button
                  v-for="n in 5"
                  :key="n"
                  type="button"
                  :aria-pressed="csatScore === n"
                  :aria-label="`${n} out of 5`"
                  @click="csatScore = n"
                >{{ ["😞", "🙁", "😐", "🙂", "😍"][n - 1] }}</button>
              </div>
              <template v-if="csatScore">
                <textarea v-model="csatComment" class="fk-input" rows="2" placeholder="Anything we could do better? (optional)" />
                <button type="button" class="fk-btn fk-btn-primary fk-btn-sm" @click="submitRating">Send rating</button>
              </template>
            </template>
          </div>
          <div ref="threadEnd" />
        </div>
        <p v-if="error" class="fk-error fk-error-inline" role="alert">{{ error }}</p>
        <div v-if="active?.status === 'closed' && !composing" class="fk-actions">
          <button type="button" class="fk-btn fk-btn-ghost fk-btn-block" @click="newThread">Start a new conversation</button>
        </div>
        <div v-else class="fk-composer-wrap">
          <div v-if="attachment" class="fk-attach-preview">
            <img :src="attachment" alt="Image to send" />
            <button type="button" class="fk-icon-btn" aria-label="Remove image" @click="attachment = null"><X :size="14" /></button>
          </div>
          <div class="fk-composer">
            <button type="button" class="fk-icon-btn" aria-label="Attach an image" title="Attach an image" @click="fileInput?.click()"><ImagePlus :size="18" /></button>
            <input ref="fileInput" type="file" accept="image/*" hidden @change="pickFile" />
            <textarea v-model="draft" class="fk-input fk-composer-input" placeholder="Write a message…" rows="2" autofocus @keydown="onComposerKey" />
            <button type="submit" class="fk-send" aria-label="Send message" :disabled="busy || (!draft.trim() && !attachment)"><Send :size="18" /></button>
          </div>
        </div>
      </form>

      <!-- My reports -->
      <div v-else-if="view === 'reports'" class="fk-scroll">
        <p v-if="!myBugs.length" class="fk-empty">You haven't reported any problems yet.</p>
        <ul class="fk-threads">
          <li v-for="b in myBugs" :key="b.id">
            <button type="button" class="fk-thread" @click="openReport(b)">
              <span class="fk-thread-main">
                <strong>{{ b.title }}</strong>
                <span class="fk-thread-preview">BUG-{{ b.number }} · reported {{ timeAgo(b.createdAt) }}</span>
              </span>
              <span class="fk-thread-meta">
                <span class="fk-status" :data-status="b.status">{{ STATUS_TEXT[b.status] }}</span>
                <span v-if="b.reporterUnread" class="fk-badge">{{ b.reporterUnread }}</span>
              </span>
            </button>
          </li>
        </ul>
      </div>

      <div v-else-if="view === 'report' && activeBug" class="fk-scroll">
        <h3 class="fk-answer-q">{{ activeBug.title }}</h3>
        <ol class="fk-progress" aria-label="Progress">
          <li v-for="(s, i) in ['open', 'in_progress', 'resolved']" :key="s"
              :data-done="['open', 'in_progress', 'resolved', 'closed'].indexOf(activeBug.status) >= i">
            {{ STATUS_TEXT[s] }}
          </li>
        </ol>
        <p v-if="activeBug.status === 'closed' && activeBug.duplicateOf" class="fk-note">This was already reported by someone else, so we're tracking it there.</p>
        <p class="fk-answer">{{ activeBug.description }}</p>
        <img v-if="activeBug.screenshot" :src="client.fileUrl(activeBug.screenshot)" alt="Your screenshot" class="fk-report-shot" />
        <div class="fk-label fk-label-gap">Updates from the team</div>
        <p v-if="!activeBug.replies.length" class="fk-empty">No updates yet. We'll post here when there's news.</p>
        <div v-for="r in activeBug.replies" :key="r.id" class="fk-msg fk-msg-them fk-msg-wide">
          <span class="fk-msg-author">{{ r.author }}</span>
          <p>{{ r.text }}</p>
          <time class="fk-msg-time">{{ timeAgo(r.at) }}</time>
        </div>
      </div>

      <!-- What's new -->
      <div v-else-if="view === 'news'" class="fk-scroll">
        <article v-for="n in news" :key="n.id" class="fk-news">
          <div class="fk-news-meta"><span class="fk-pill">{{ n.tag }}</span> {{ timeAgo(n.createdAt) }}</div>
          <h3>{{ n.title }}</h3>
          <p>{{ n.body }}</p>
        </article>
        <p v-if="!news.length" class="fk-empty">No announcements yet.</p>
      </div>

      <!-- Done -->
      <div v-else-if="view === 'done' && done" class="fk-done">
        <div class="fk-done-mark" aria-hidden="true">✓</div>
        <p>{{ done.body }}</p>
        <button type="button" class="fk-btn fk-btn-ghost" @click="home">Back to start</button>
      </div>

      <div v-else class="fk-done"><FileQuestion :size="24" /><button type="button" class="fk-btn fk-btn-ghost" @click="home">Back to start</button></div>
    </section>

    <button
      type="button"
      class="fk-launcher"
      :aria-label="open ? 'Close feedback panel' : 'Open help, feedback and support'"
      :aria-expanded="open"
      @click="toggle"
    >
      <X v-if="open" :size="22" />
      <MessageCircle v-else :size="22" />
      <span v-if="!open && launcherCount" class="fk-launcher-dot">{{ launcherCount }}</span>
    </button>

    <AnnotationEditor v-if="rawShot" :image="rawShot" @cancel="rawShot = null" @done="onEditorDone" />
  </div>
</template>
