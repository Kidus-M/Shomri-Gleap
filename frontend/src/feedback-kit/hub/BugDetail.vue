<script setup lang="ts">
import { computed, onMounted, ref, shallowRef, watch } from "vue";
import { RouterLink } from "vue-router";
import {
  ArrowLeft, Check, Copy, ExternalLink, MousePointerClick, Navigation, PlayCircle, Send, Sparkles, TextCursorInput, TriangleAlert, X,
} from "lucide-vue-next";
import type { BugReport, BugStatus, Priority, SimilarBug } from "../types";
import { createFeedbackClient } from "../api";
import Avatar from "./Avatar.vue";
import PriorityBadge from "./PriorityBadge.vue";
import ReporterBadge from "./ReporterBadge.vue";
import ReplayPlayer from "./ReplayPlayer.vue";
import { PRIORITY_META, STATUS_META, btnPrimary, btnSecondary, clockTime, inputClass, selectClass, timeAgo, type ReplayHandle } from "./ui";

type Tab = "overview" | "replay" | "timeline" | "console" | "network" | "environment";
interface TimelineItem { at: number; kind: string; label: string; detail?: string; bad?: boolean }

const props = withDefaults(defineProps<{ id: string; basePath: string; actor: string; team: string[]; apiBase?: string }>(), { apiBase: "/api/feedback" });
const client = createFeedbackClient(props.apiBase);

const bug = ref<BugReport | null>(null);
const missing = ref(false);
const tab = ref<Tab>("overview");
const replay = shallowRef<{ timestamp: number }[] | null>(null);
const replayError = ref(false);
const similar = ref<SimilarBug[]>([]);
const note = ref("");
const reply = ref("");
const tagDraft = ref("");
const triaging = ref(false);
const copied = ref(false);
let handle: ReplayHandle | null = null;
let pendingSeek: number | null = null;

async function load() {
  try {
    bug.value = await client.getBug(props.id);
    similar.value = await client.similarBugs(props.id);
  } catch {
    missing.value = true;
  }
}
onMounted(load);
watch(() => props.id, () => {
  replay.value = null;
  tab.value = "overview";
  load();
});

watch(tab, async (t) => {
  if (t !== "replay" || !bug.value?.replay || replay.value || replayError.value) return;
  try {
    replay.value = (await client.replay(bug.value.replay)).events;
  } catch {
    replayError.value = true;
  }
});

function onReady(h: ReplayHandle) {
  handle = h;
  if (pendingSeek) {
    h.seekTo(pendingSeek);
    pendingSeek = null;
  }
}
function jumpTo(at: number) {
  if (!bug.value?.replay) return;
  if (handle && tab.value === "replay") handle.seekTo(at);
  else {
    pendingSeek = at;
    handle = null;
    tab.value = "replay";
  }
}

async function update(patch: Partial<{ status: BugStatus; priority: Priority; assignee: string; tags: string[]; duplicateOf: string }>) {
  if (!bug.value) return;
  bug.value = await client.updateBug(bug.value.id, patch);
}
async function addNote() {
  if (!bug.value || !note.value.trim()) return;
  bug.value = await client.addBugNote(bug.value.id, note.value.trim());
  note.value = "";
}
async function sendReply() {
  if (!bug.value || !reply.value.trim()) return;
  bug.value = await client.replyToReporter(bug.value.id, reply.value.trim());
  reply.value = "";
}
async function runTriage() {
  if (!bug.value) return;
  triaging.value = true;
  try {
    bug.value = await client.triage(bug.value.id);
  } finally {
    triaging.value = false;
  }
}
function addTag() {
  const t = tagDraft.value.trim().toLowerCase();
  if (bug.value && t && !bug.value.tags.includes(t)) update({ tags: [...bug.value.tags, t] });
  tagDraft.value = "";
}

const timeline = computed<TimelineItem[]>(() => {
  const b = bug.value;
  if (!b) return [];
  return [
    ...b.breadcrumbs.map((c) => ({ at: c.at, kind: c.kind, label: c.label, bad: c.kind === "error" })),
    ...b.networkLogs.filter((n) => n.status === 0 || n.status >= 400).map((n) => ({ at: n.at, kind: "network", label: `${n.method} ${n.url} failed`, detail: n.status ? `HTTP ${n.status}` : n.error, bad: true })),
    ...b.consoleLogs.filter((c) => c.level === "error" || c.level === "warn").map((c) => ({ at: c.at, kind: "console", label: c.message.split("\n")[0], bad: c.level === "error" })),
  ].sort((x, y) => x.at - y.at);
});
const errorCount = computed(() => bug.value?.consoleLogs.filter((c) => c.level === "error").length ?? 0);
const failedRequests = computed(() => bug.value?.networkLogs.filter((n) => n.status === 0 || n.status >= 400).length ?? 0);
const duplicateTarget = computed(() => similar.value.find((s) => s.id === bug.value?.duplicateOf));
const tabs = computed(() => [
  { id: "overview" as Tab, label: "Overview" },
  ...(bug.value?.replay ? [{ id: "replay" as Tab, label: "Session replay" }] : []),
  { id: "timeline" as Tab, label: "Steps", count: timeline.value.length },
  { id: "console" as Tab, label: "Console", count: bug.value?.consoleLogs.length },
  { id: "network" as Tab, label: "Network", count: bug.value?.networkLogs.length },
  { id: "environment" as Tab, label: "Environment" },
]);
const envRows = computed(() => {
  const e = bug.value?.environment;
  if (!e) return [];
  return [
    ["Page", e.url], ["Page title", e.pageTitle], ["Browser", e.browser], ["Operating system", e.os], ["Window size", e.viewport],
    ["Screen", e.screen], ["Language", e.language], ["Time zone", e.timezone], ["Came from", e.referrer || "Direct"], ["User agent", e.userAgent],
    ...Object.entries(bug.value?.customData ?? {}).map(([k, v]) => [k, v]),
  ];
});
const timelineIcon = (kind: string) => ({ click: MousePointerClick, navigation: Navigation, input: TextCursorInput }[kind] ?? TriangleAlert);

/** A ready-to-paste issue for GitHub, GitLab, Jira or Linear. */
async function copyAsIssue() {
  const b = bug.value;
  if (!b) return;
  const t = b.triage;
  const lines = [
    `## BUG-${b.number}: ${b.title}`, "",
    `**Reported by:** ${b.reporter.name} (${b.reporter.kind === "visitor" ? "visitor, not signed in" : "signed-in user"}) · ${new Date(b.createdAt).toLocaleString()}`,
    `**Priority:** ${PRIORITY_META[b.priority].label} · **Page:** ${b.environment.url}`,
    `**Environment:** ${b.environment.browser}, ${b.environment.os}, ${b.environment.viewport}`,
    ...Object.entries(b.customData).map(([k, v]) => `**${k}:** ${v}`), "",
    "### What happened", b.description, "",
  ];
  if (t) lines.push("### Steps to reproduce", ...t.stepsToReproduce.map((s, i) => `${i + 1}. ${s}`), "", "### Suspected cause", t.suspectedCause, "");
  else if (b.breadcrumbs.length) lines.push("### Recorded steps", ...b.breadcrumbs.slice(-10).map((c, i) => `${i + 1}. ${c.label}`), "");
  const errs = b.consoleLogs.filter((c) => c.level === "error").slice(-5);
  if (errs.length) lines.push("### Console errors", "```", ...errs.map((c) => c.message), "```", "");
  const failed = b.networkLogs.filter((n) => n.status === 0 || n.status >= 400).slice(-5);
  if (failed.length) lines.push("### Failed requests", ...failed.map((n) => `- \`${n.method} ${n.url}\` → ${n.status || "network error"} (${n.durationMs} ms)`), "");
  lines.push(`Full report with replay: ${window.location.origin}${props.basePath}/${b.id}`);
  await navigator.clipboard.writeText(lines.join("\n"));
  copied.value = true;
  setTimeout(() => (copied.value = false), 2000);
}
</script>

<template>
  <div v-if="missing" class="rounded-xl border border-line bg-white p-10 text-center">
    <p class="font-medium text-ink">This bug report doesn't exist anymore.</p>
    <RouterLink :to="basePath" class="mt-3 inline-block text-sm font-medium text-pine-700 hover:underline">Go back to all bugs</RouterLink>
  </div>
  <p v-else-if="!bug" class="text-sm text-muted">Loading bug report…</p>
  <div v-else class="grid gap-5 lg:grid-cols-[minmax(0,1fr)_320px]">
    <div class="min-w-0">
      <div class="mb-3 flex flex-wrap items-center gap-2">
        <RouterLink :to="basePath" class="inline-flex items-center gap-1 text-sm text-ink-2 hover:text-ink"><ArrowLeft class="size-4" /> All bugs</RouterLink>
        <button type="button" :class="[btnSecondary, 'ml-auto h-8 px-3']" @click="copyAsIssue">
          <Check v-if="copied" class="size-4 text-pine-600" /><Copy v-else class="size-4" />
          {{ copied ? "Copied" : "Copy as issue" }}
        </button>
      </div>
      <div class="mb-1 text-sm tabular-nums text-muted">BUG-{{ bug.number }} · reported {{ timeAgo(bug.createdAt) }} by {{ bug.reporter.name }}</div>
      <h1 class="text-2xl font-semibold tracking-tight text-balance text-ink">{{ bug.title }}</h1>
      <p v-if="bug.duplicateOf" class="mt-2 text-sm text-ink-2">
        Closed as a duplicate of
        <RouterLink :to="`${basePath}/${bug.duplicateOf}`" class="font-medium text-pine-700 hover:underline">{{ duplicateTarget ? `BUG-${duplicateTarget.number}` : "another bug" }}</RouterLink>.
        <button type="button" class="text-muted underline" @click="update({ duplicateOf: '' })">Undo</button>
      </p>
      <div class="mt-3 flex flex-wrap gap-2 text-[13px]">
        <span v-if="errorCount" class="inline-flex items-center gap-1 rounded-md bg-[#fbe4e4] px-2 py-1 font-medium text-[#a12d2d]"><TriangleAlert class="size-3.5" />{{ errorCount }} console error{{ errorCount > 1 ? "s" : "" }}</span>
        <span v-if="failedRequests" class="inline-flex items-center gap-1 rounded-md bg-[#fbe4e4] px-2 py-1 font-medium text-[#a12d2d]">{{ failedRequests }} failed request{{ failedRequests > 1 ? "s" : "" }}</span>
        <button v-if="bug.replay" type="button" class="inline-flex items-center gap-1 rounded-md bg-pine-50 px-2 py-1 font-medium text-pine-700 hover:bg-pine-100" @click="tab = 'replay'">
          <PlayCircle class="size-3.5" /> Watch {{ bug.replayDurationMs ? `${Math.max(1, Math.round(bug.replayDurationMs / 1000))}s` : "" }} replay
        </button>
        <span class="inline-flex items-center gap-1 rounded-md bg-canvas px-2 py-1 text-ink-2">{{ bug.environment.browser }} · {{ bug.environment.os }}</span>
        <span v-if="bug.customData.appVersion" class="inline-flex items-center gap-1 rounded-md bg-canvas px-2 py-1 text-ink-2">v{{ bug.customData.appVersion }}</span>
      </div>

      <div role="tablist" aria-label="Report details" class="mt-5 flex gap-1 overflow-x-auto border-b border-line">
        <button
          v-for="t in tabs"
          :key="t.id"
          role="tab"
          type="button"
          :aria-selected="tab === t.id"
          class="-mb-px shrink-0 border-b-2 border-transparent px-3 py-2 text-sm text-ink-2 hover:text-ink aria-selected:border-pine-600 aria-selected:font-semibold aria-selected:text-ink"
          @click="tab = t.id"
        >
          {{ t.label }}
          <span v-if="'count' in t && t.count !== undefined" class="ml-1.5 rounded bg-canvas px-1.5 text-[11.5px] tabular-nums text-muted">{{ t.count }}</span>
        </button>
      </div>

      <div class="pt-4">
        <div v-if="tab === 'overview'" class="space-y-4">
          <section class="rounded-xl border border-line bg-white p-4">
            <h2 class="mb-1.5 text-sm font-semibold text-ink">What went wrong</h2>
            <p class="whitespace-pre-wrap text-[14.5px] leading-relaxed text-ink-2">{{ bug.description }}</p>
          </section>

          <section class="rounded-xl border border-[#d9dcf7] bg-[#f6f7fe] p-4">
            <div class="flex flex-wrap items-center gap-2">
              <h2 class="flex items-center gap-1.5 text-sm font-semibold text-ink"><Sparkles class="size-4 text-chat" /> AI triage</h2>
              <span v-if="bug.triage" class="text-[12px] text-muted">{{ bug.triage.source === "fallback" ? "Rule-based (no AI key set)" : "By AI" }} · {{ timeAgo(bug.triage.at) }}</span>
              <button type="button" :class="[btnSecondary, 'ml-auto h-8 px-3']" :disabled="triaging" @click="runTriage">
                {{ triaging ? "Analysing…" : bug.triage ? "Run again" : "Analyse this report" }}
              </button>
            </div>
            <p v-if="!bug.triage" class="mt-2 text-sm text-ink-2">Summarises the report, writes reproduction steps from the recorded session, points to the likely cause in the logs and suggests a priority.</p>
            <div v-else class="mt-3 grid gap-3 text-sm">
              <p class="text-ink">{{ bug.triage.summary }}</p>
              <div>
                <h3 class="mb-1 text-[12.5px] font-semibold text-ink-2">Steps to reproduce</h3>
                <ol class="list-decimal space-y-0.5 pl-5 text-ink">
                  <li v-for="(s, i) in bug.triage.stepsToReproduce" :key="i">{{ s }}</li>
                </ol>
              </div>
              <div>
                <h3 class="mb-1 text-[12.5px] font-semibold text-ink-2">Likely cause</h3>
                <p class="break-words text-ink">{{ bug.triage.suspectedCause }}</p>
              </div>
              <div class="flex flex-wrap items-center gap-2 text-[13px] text-ink-2">
                Suggested priority <PriorityBadge :priority="bug.triage.suggestedPriority" />
                <span v-if="bug.triage.area">· Area: {{ bug.triage.area }}</span>
                <button
                  v-if="bug.triage.suggestedPriority !== bug.priority"
                  type="button"
                  class="font-medium text-pine-700 hover:underline"
                  @click="update({ priority: bug.triage!.suggestedPriority })"
                >Apply priority</button>
              </div>
            </div>
          </section>

          <section v-if="bug.screenshot" class="overflow-hidden rounded-xl border border-line bg-white">
            <div class="flex items-center justify-between border-b border-line px-4 py-2.5">
              <h2 class="text-sm font-semibold text-ink">Marked-up screenshot</h2>
              <a :href="client.fileUrl(bug.screenshot)" target="_blank" rel="noreferrer" class="inline-flex items-center gap-1 text-sm text-pine-700 hover:underline">
                Open full size <ExternalLink class="size-3.5" />
              </a>
            </div>
            <img :src="client.fileUrl(bug.screenshot)" :alt="`Screenshot attached to BUG-${bug.number}`" class="block w-full bg-canvas" />
          </section>
          <p v-else class="rounded-xl border border-dashed border-line px-4 py-6 text-center text-sm text-muted">The reporter didn't attach a screenshot.</p>
        </div>

        <section v-else-if="tab === 'replay'" class="rounded-xl border border-line bg-white p-3">
          <p v-if="replayError" class="p-6 text-sm text-muted">The replay file couldn't be loaded.</p>
          <ReplayPlayer v-else-if="replay" :events="replay" @ready="onReady" />
          <p v-else class="p-6 text-sm text-muted">Loading replay…</p>
          <p class="px-1 pt-2 text-[12.5px] text-muted">Shows the reporter's last minute on the page before they sent the report. Click a step or log line to jump there.</p>
        </section>

        <ol v-else-if="tab === 'timeline'" class="space-y-0.5 rounded-xl border border-line bg-white p-2">
          <li v-if="!timeline.length" class="p-6 text-center text-sm text-muted">No steps were captured.</li>
          <li v-for="(t, i) in timeline" :key="i">
            <button
              type="button"
              :disabled="!bug.replay"
              class="flex w-full items-start gap-3 rounded-lg px-2.5 py-2 text-left text-sm enabled:hover:bg-canvas disabled:cursor-default"
              @click="jumpTo(t.at)"
            >
              <span class="w-[68px] shrink-0 pt-px text-[12px] tabular-nums text-muted">{{ clockTime(t.at) }}</span>
              <component :is="timelineIcon(t.kind)" :class="['mt-0.5 size-4 shrink-0', t.bad ? 'text-bug' : 'text-ink-2']" />
              <span class="min-w-0">
                <span :class="['block break-words', t.bad ? 'text-[#a12d2d]' : 'text-ink']">{{ t.label }}</span>
                <span v-if="t.detail" class="block text-[12.5px] text-muted">{{ t.detail }}</span>
              </span>
            </button>
          </li>
        </ol>

        <div v-else-if="tab === 'console'" class="overflow-hidden rounded-xl border border-line bg-[#141923] font-mono text-[12.5px]">
          <p v-if="!bug.consoleLogs.length" class="p-6 text-center text-[#9aa3b5]">No console output was captured.</p>
          <button
            v-for="(c, i) in bug.consoleLogs"
            :key="i"
            type="button"
            :disabled="!bug.replay"
            :class="['flex w-full gap-3 border-b border-white/5 px-3 py-1.5 text-left enabled:hover:bg-white/5',
              c.level === 'error' ? 'bg-[#3a1d22] text-[#ffb4b4]' : c.level === 'warn' ? 'bg-[#33291a] text-[#f5d08a]' : 'text-[#d5dae3]']"
            @click="jumpTo(c.at)"
          >
            <span class="shrink-0 text-[#7d8698]">{{ clockTime(c.at) }}</span>
            <span class="w-11 shrink-0 uppercase text-[#7d8698]">{{ c.level }}</span>
            <span class="min-w-0 whitespace-pre-wrap break-words">{{ c.message }}</span>
          </button>
        </div>

        <div v-else-if="tab === 'network'" class="overflow-x-auto rounded-xl border border-line bg-white">
          <table class="w-full min-w-[560px] text-left text-[13px]">
            <thead class="border-b border-line text-[12px] text-muted">
              <tr>
                <th class="px-3 py-2 font-medium">Time</th><th class="px-3 py-2 font-medium">Method</th><th class="px-3 py-2 font-medium">URL</th>
                <th class="px-3 py-2 font-medium">Status</th><th class="px-3 py-2 text-right font-medium">Duration</th>
              </tr>
            </thead>
            <tbody class="font-mono">
              <tr v-if="!bug.networkLogs.length"><td colspan="5" class="px-3 py-8 text-center font-sans text-muted">No requests were captured.</td></tr>
              <tr v-for="(n, i) in bug.networkLogs" :key="i" :class="['border-b border-line last:border-0', (n.status === 0 || n.status >= 400) && 'bg-[#fdf2f2]']">
                <td class="px-3 py-1.5 text-muted">{{ clockTime(n.at) }}</td>
                <td class="px-3 py-1.5">{{ n.method }}</td>
                <td class="max-w-[360px] truncate px-3 py-1.5" :title="n.url">{{ n.url }}</td>
                <td :class="['px-3 py-1.5 font-semibold', n.status === 0 || n.status >= 400 ? 'text-bug' : 'text-pine-700']">{{ n.status || "failed" }}</td>
                <td class="px-3 py-1.5 text-right text-muted">{{ n.durationMs }} ms</td>
              </tr>
            </tbody>
          </table>
        </div>

        <dl v-else class="grid gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-2">
          <div v-for="[k, v] in envRows" :key="k" class="bg-white px-4 py-3">
            <dt class="text-[12px] text-muted">{{ k }}</dt>
            <dd class="mt-0.5 break-words text-sm text-ink">{{ v }}</dd>
          </div>
        </dl>
      </div>
    </div>

    <aside class="space-y-4 lg:pt-10">
      <section class="space-y-3 rounded-xl border border-line bg-white p-4">
        <label class="block">
          <span class="mb-1 block text-[12.5px] font-medium text-muted">Status</span>
          <select :value="bug.status" :class="[selectClass, 'w-full']" @change="update({ status: ($event.target as HTMLSelectElement).value as BugStatus })">
            <option v-for="(m, s) in STATUS_META" :key="s" :value="s">{{ m.label }}</option>
          </select>
        </label>
        <label class="block">
          <span class="mb-1 block text-[12.5px] font-medium text-muted">Priority</span>
          <select :value="bug.priority" :class="[selectClass, 'w-full']" @change="update({ priority: ($event.target as HTMLSelectElement).value as Priority })">
            <option v-for="(m, p) in PRIORITY_META" :key="p" :value="p">{{ m.label }}</option>
          </select>
        </label>
        <label class="block">
          <span class="mb-1 block text-[12.5px] font-medium text-muted">Assignee</span>
          <select :value="bug.assignee ?? ''" :class="[selectClass, 'w-full']" @change="update({ assignee: ($event.target as HTMLSelectElement).value })">
            <option value="">Unassigned</option>
            <option v-for="t in team" :key="t" :value="t">{{ t }}</option>
          </select>
        </label>
        <div>
          <span class="mb-1 block text-[12.5px] font-medium text-muted">Tags</span>
          <div class="flex flex-wrap gap-1.5">
            <span
              v-for="t in bug.tags"
              :key="t"
              :class="['inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[12.5px]', bug.aiTags?.includes(t) ? 'bg-[#eaecfb] text-chat' : 'bg-canvas text-ink-2']"
              :title="bug.aiTags?.includes(t) ? (bug.tagSource === 'ai' ? 'Added by AI' : 'Added by keyword rules (no AI key)') : 'Added by your team'"
            >
              <Sparkles v-if="bug.aiTags?.includes(t)" class="size-3" />{{ t }}
              <button type="button" :aria-label="`Remove tag ${t}`" class="text-muted hover:text-ink" @click="update({ tags: bug.tags.filter((x) => x !== t) })"><X class="size-3" /></button>
            </span>
            <input v-model="tagDraft" placeholder="Add tag" aria-label="Add a tag" class="h-6 min-w-20 flex-1 bg-transparent text-[13px] outline-none placeholder:text-muted" @keydown.enter.prevent="addTag" />
          </div>
        </div>
        <div>
          <span class="mb-1 block text-[12.5px] font-medium text-muted">Reporter</span>
          <div class="flex items-center gap-2 text-sm">
            <Avatar :name="bug.reporter.name" />
            <span class="min-w-0">
              <span class="block font-medium text-ink">{{ bug.reporter.name }}</span>
              <span v-if="bug.reporter.email" class="block truncate text-[12.5px] text-muted">{{ bug.reporter.email }}</span>
              <span v-if="bug.reporter.title" class="block truncate text-[12.5px] text-muted">{{ bug.reporter.title }}</span>
            </span>
          </div>
          <div class="mt-2"><ReporterBadge :reporter="bug.reporter" /></div>
        </div>
      </section>

      <section v-if="similar.length" class="rounded-xl border border-line bg-white p-4">
        <h2 class="mb-2 text-sm font-semibold text-ink">Possible duplicates</h2>
        <ul class="space-y-2.5">
          <li v-for="s in similar" :key="s.id" class="text-[13px]">
            <RouterLink :to="`${basePath}/${s.id}`" class="font-medium text-ink hover:text-pine-700">BUG-{{ s.number }} {{ s.title }}</RouterLink>
            <div class="mt-0.5 flex items-center gap-2 text-muted">
              <span>{{ s.reason }} · {{ STATUS_META[s.status].label }}</span>
              <button v-if="bug.duplicateOf !== s.id" type="button" class="ml-auto shrink-0 font-medium text-pine-700 hover:underline" @click="update({ duplicateOf: s.id })">Mark duplicate</button>
            </div>
          </li>
        </ul>
      </section>

      <section class="rounded-xl border border-line bg-white p-4">
        <h2 class="text-sm font-semibold text-ink">Update the reporter</h2>
        <p class="mb-2 text-[12.5px] text-muted">
          <template v-if="bug.reporter.kind === 'visitor'">This person wasn't signed in. They see updates under My reports only in the browser they reported from<template v-if="bug.reporter.email">, so you may also want to email {{ bug.reporter.email }}</template>.</template>
          <template v-else>{{ bug.reporter.name.split(" ")[0] }} sees this under My reports in the widget, along with status changes.</template>
        </p>
        <div v-for="r in bug.replies" :key="r.id" class="mb-2 rounded-lg bg-pine-50 px-3 py-2 text-[13px]">
          <span class="font-medium text-ink">{{ r.author }}</span> <span class="text-muted">{{ timeAgo(r.at) }}</span>
          <p class="whitespace-pre-wrap text-ink-2">{{ r.text }}</p>
        </div>
        <form class="space-y-2" @submit.prevent="sendReply">
          <textarea v-model="reply" rows="2" placeholder="E.g. Thanks! We found the cause and a fix ships tomorrow." aria-label="Message to the reporter" :class="inputClass" />
          <button type="submit" :disabled="!reply.trim()" :class="[btnPrimary, 'h-8 px-3']"><Send class="size-3.5" /> Send update</button>
        </form>
      </section>

      <section class="rounded-xl border border-line bg-white p-4">
        <h2 class="mb-2 text-sm font-semibold text-ink">Team notes</h2>
        <ul class="mb-3 space-y-3">
          <li v-if="!bug.notes.length" class="text-[13px] text-muted">Notes are only visible to your team.</li>
          <li v-for="n in bug.notes" :key="n.id" class="flex gap-2">
            <Avatar :name="n.author" :size="22" />
            <div class="min-w-0 text-[13px]">
              <span class="font-medium text-ink">{{ n.author }}</span> <span class="text-muted">{{ timeAgo(n.at) }}</span>
              <p class="whitespace-pre-wrap break-words text-ink-2">{{ n.text }}</p>
            </div>
          </li>
        </ul>
        <form class="space-y-2" @submit.prevent="addNote">
          <textarea v-model="note" rows="2" placeholder="Add a note for the team" aria-label="Add a note" :class="inputClass" />
          <button type="submit" :disabled="!note.trim()" :class="[btnSecondary, 'h-8 px-3']">Add note</button>
        </form>
      </section>

      <section class="rounded-xl border border-line bg-white p-4">
        <h2 class="mb-2 text-sm font-semibold text-ink">Activity</h2>
        <ol class="space-y-2 text-[13px]">
          <li v-for="(a, i) in [...bug.activity].reverse()" :key="i" class="flex gap-2">
            <span class="mt-1.5 size-1.5 shrink-0 rounded-full bg-line" />
            <span class="text-ink-2">{{ a.text }} <span class="text-muted">· {{ timeAgo(a.at) }}</span></span>
          </li>
        </ol>
      </section>
    </aside>
  </div>
</template>
