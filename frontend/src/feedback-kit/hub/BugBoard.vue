<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import { Camera, LayoutGrid, List, PlayCircle, Search, Sparkles, Tags, TriangleAlert } from "lucide-vue-next";
import type { BugReport, BugStatus, Priority } from "../types";
import { createFeedbackClient } from "../api";
import Avatar from "./Avatar.vue";
import PriorityBadge from "./PriorityBadge.vue";
import ReporterBadge from "./ReporterBadge.vue";
import { PRIORITY_META, STATUS_META, selectClass, timeAgo } from "./ui";

const props = withDefaults(defineProps<{ basePath: string; actor: string; team: string[]; apiBase?: string }>(), { apiBase: "/api/feedback" });
const client = createFeedbackClient(props.apiBase);
const COLUMNS: BugStatus[] = ["open", "in_progress", "resolved", "closed"];

const bugs = ref<BugReport[] | null>(null);
const query = ref("");
const priority = ref<Priority | "all">("all");
const assignee = ref<string>("all");
const layout = ref<"board" | "list">("board");
const dragging = ref<string | null>(null);
const over = ref<BugStatus | null>(null);
const error = ref<string | null>(null);
const tagging = ref(false);
const untagged = computed(() => (bugs.value ?? []).filter((b) => !b.tags.length).length);
async function tagUntagged() {
  tagging.value = true;
  try {
    await client.autoTagBugs();
    await load();
  } finally {
    tagging.value = false;
  }
}
let timer: ReturnType<typeof setInterval> | undefined;

async function load() {
  try {
    bugs.value = await client.listBugs();
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Couldn't load bugs.";
  }
}
onMounted(() => {
  load();
  timer = setInterval(load, 15_000);
  try {
    const saved = localStorage.getItem("fk-board-layout");
    if (saved === "list" || saved === "board") layout.value = saved;
  } catch { /* storage blocked */ }
});
onBeforeUnmount(() => clearInterval(timer));

function setLayout(l: "board" | "list") {
  layout.value = l;
  try { localStorage.setItem("fk-board-layout", l); } catch { /* storage blocked */ }
}

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase();
  return (bugs.value ?? [])
    .filter((b) => priority.value === "all" || b.priority === priority.value)
    .filter((b) => assignee.value === "all" || (assignee.value === "none" ? !b.assignee : b.assignee === assignee.value))
    .filter((b) => !q || `bug-${b.number} ${b.title} ${b.description} ${b.reporter.name} ${b.tags.join(" ")} ${b.environment.url ?? ""}`.toLowerCase().includes(q))
    .sort((a, b) => PRIORITY_META[a.priority].rank - PRIORITY_META[b.priority].rank || b.createdAt.localeCompare(a.createdAt));
});
const inColumn = (s: BugStatus) => filtered.value.filter((b) => b.status === s);
const errorCount = (b: BugReport) =>
  b.consoleLogs.filter((l) => l.level === "error").length + b.networkLogs.filter((n) => n.status === 0 || n.status >= 400).length;

async function move(id: string, status: BugStatus) {
  const bug = bugs.value?.find((b) => b.id === id);
  if (!bug || bug.status === status) return;
  bug.status = status;
  try {
    await client.updateBug(id, { status });
  } catch {
    error.value = "Couldn't move that bug. Refreshing.";
    load();
  }
}
function onDrop(e: DragEvent, status: BugStatus) {
  over.value = null;
  const id = e.dataTransfer?.getData("text/plain");
  if (id) move(id, status);
}
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <div class="flex flex-wrap items-center gap-2 pb-4">
      <label class="relative min-w-56 flex-1 sm:max-w-80">
        <span class="sr-only">Search bugs</span>
        <Search class="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted" />
        <input v-model="query" placeholder="Search title, reporter, tag, page or BUG-number" :class="[selectClass, 'w-full pl-8']" />
      </label>
      <select v-model="priority" aria-label="Filter by priority" :class="selectClass">
        <option value="all">All priorities</option>
        <option v-for="(m, p) in PRIORITY_META" :key="p" :value="p">{{ m.label }}</option>
      </select>
      <select v-model="assignee" aria-label="Filter by assignee" :class="selectClass">
        <option value="all">Anyone</option>
        <option value="none">Unassigned</option>
        <option v-for="t in team" :key="t" :value="t">{{ t === actor ? `${t} (me)` : t }}</option>
      </select>
      <button
        v-if="untagged"
        type="button"
        class="inline-flex h-9 items-center gap-1.5 rounded-lg border border-line bg-white px-3 text-sm text-ink hover:bg-canvas disabled:opacity-50"
        :disabled="tagging"
        @click="tagUntagged"
      >
        <Tags class="size-4 text-chat" /> {{ tagging ? "Tagging…" : `Tag ${untagged} untagged` }}
      </button>
      <div class="ml-auto flex rounded-lg border border-line bg-white p-0.5" role="group" aria-label="Layout">
        <button
          v-for="l in (['board', 'list'] as const)"
          :key="l"
          type="button"
          :aria-pressed="layout === l"
          class="flex h-8 items-center gap-1.5 rounded-md px-2.5 text-sm text-ink-2 aria-pressed:bg-canvas aria-pressed:font-semibold aria-pressed:text-ink"
          @click="setLayout(l)"
        >
          <LayoutGrid v-if="l === 'board'" class="size-4" /><List v-else class="size-4" />
          {{ l === "board" ? "Board" : "List" }}
        </button>
      </div>
    </div>

    <p v-if="error" class="mb-3 rounded-lg bg-[#fbe4e4] px-3 py-2 text-sm text-[#a12d2d]" role="alert">{{ error }}</p>

    <p v-if="!bugs" class="text-sm text-muted">Loading bugs…</p>
    <div v-else-if="layout === 'board'" class="grid min-h-0 flex-1 auto-cols-[minmax(260px,1fr)] grid-flow-col gap-3 overflow-x-auto pb-2">
      <section
        v-for="status in COLUMNS"
        :key="status"
        :aria-label="STATUS_META[status].label"
        :class="['flex min-h-48 flex-col rounded-xl border p-2 transition-colors', over === status && dragging ? 'border-pine-500 bg-pine-50' : 'border-transparent bg-canvas']"
        @dragover.prevent="over = status"
        @dragleave="over = over === status ? null : over"
        @drop.prevent="onDrop($event, status)"
      >
        <header class="flex items-center gap-2 px-1.5 pb-2 pt-1">
          <span :class="['inline-block size-2 rounded-full', STATUS_META[status].dot]" aria-hidden="true" />
          <h3 class="text-sm font-semibold text-ink">{{ STATUS_META[status].label }}</h3>
          <span class="text-sm text-muted">{{ inColumn(status).length }}</span>
        </header>
        <ul class="flex flex-col gap-2 overflow-y-auto">
          <li
            v-for="b in inColumn(status)"
            :key="b.id"
            draggable="true"
            :class="dragging === b.id ? 'opacity-40' : ''"
            @dragstart="(e) => { e.dataTransfer?.setData('text/plain', b.id); dragging = b.id; }"
            @dragend="dragging = null"
          >
            <RouterLink
              :to="`${basePath}/${b.id}`"
              draggable="false"
              class="block rounded-lg border border-line bg-white p-3 shadow-[0_1px_0_rgba(24,32,47,0.04)] transition-colors hover:border-[#c9ceda]"
            >
              <div class="mb-1.5 flex items-center gap-2 text-[12px] text-muted">
                <span class="tabular-nums">BUG-{{ b.number }}</span>
                <PriorityBadge :priority="b.priority" />
                <span class="ml-auto">{{ timeAgo(b.createdAt) }}</span>
              </div>
              <p class="line-clamp-2 text-[13.5px] font-medium leading-snug text-ink">{{ b.title }}</p>
              <div v-if="b.tags.length" class="mt-2 flex flex-wrap gap-1">
                <span
                  v-for="t in b.tags.slice(0, 3)"
                  :key="t"
                  :class="['rounded px-1.5 py-px text-[11.5px]', b.aiTags?.includes(t) ? 'bg-[#eaecfb] text-chat' : 'bg-canvas text-ink-2']"
                >{{ t }}</span>
                <span v-if="b.tags.length > 3" class="px-1 text-[11.5px] text-muted">+{{ b.tags.length - 3 }}</span>
              </div>
              <div class="mt-2.5 flex items-center gap-2 text-[12px] text-muted">
                <Avatar :name="b.assignee ?? b.reporter.name" :size="20" />
                <span class="truncate">{{ b.assignee ?? `From ${b.reporter.name}` }}</span>
                <ReporterBadge :reporter="b.reporter" compact />
                <span class="ml-auto flex items-center gap-2">
                  <Sparkles v-if="b.triage" class="size-3.5 text-chat" aria-label="Triaged by AI" />
                  <Camera v-if="b.screenshot" class="size-3.5" aria-label="Has screenshot" />
                  <PlayCircle v-if="b.replay" class="size-3.5" aria-label="Has session replay" />
                  <span v-if="errorCount(b)" class="flex items-center gap-0.5 text-bug" :title="`${errorCount(b)} errors captured`">
                    <TriangleAlert class="size-3.5" />{{ errorCount(b) }}
                  </span>
                </span>
              </div>
            </RouterLink>
          </li>
          <li v-if="!inColumn(status).length" class="px-1.5 py-6 text-center text-[13px] text-muted">Drag a bug here</li>
        </ul>
      </section>
    </div>
    <div v-else class="overflow-x-auto rounded-xl border border-line bg-white">
      <table class="w-full min-w-[760px] text-left text-sm">
        <thead class="border-b border-line text-[12.5px] text-muted">
          <tr>
            <th class="px-4 py-2.5 font-medium">Bug</th>
            <th class="px-3 py-2.5 font-medium">Status</th>
            <th class="px-3 py-2.5 font-medium">Priority</th>
            <th class="px-3 py-2.5 font-medium">Reporter</th>
            <th class="px-3 py-2.5 font-medium">Assignee</th>
            <th class="px-3 py-2.5 font-medium">Reported</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="b in filtered" :key="b.id" class="border-b border-line last:border-0 hover:bg-canvas/60">
            <td class="px-4 py-2.5">
              <RouterLink :to="`${basePath}/${b.id}`" class="font-medium text-ink hover:text-pine-700">
                <span class="mr-2 tabular-nums text-muted">BUG-{{ b.number }}</span>{{ b.title }}
              </RouterLink>
              <span v-for="t in b.tags.slice(0, 3)" :key="t" :class="['ml-1.5 rounded px-1.5 py-px text-[11.5px]', b.aiTags?.includes(t) ? 'bg-[#eaecfb] text-chat' : 'bg-canvas text-ink-2']">{{ t }}</span>
            </td>
            <td class="px-3 py-2.5">
              <select :aria-label="`Status of BUG-${b.number}`" :value="b.status" class="rounded-md bg-transparent py-1 text-sm" @change="move(b.id, ($event.target as HTMLSelectElement).value as BugStatus)">
                <option v-for="s in COLUMNS" :key="s" :value="s">{{ STATUS_META[s].label }}</option>
              </select>
            </td>
            <td class="px-3 py-2.5"><PriorityBadge :priority="b.priority" /></td>
            <td class="px-3 py-2.5 text-ink-2"><span class="mr-1.5">{{ b.reporter.name }}</span><ReporterBadge :reporter="b.reporter" compact /></td>
            <td class="px-3 py-2.5 text-ink-2"><span v-if="b.assignee">{{ b.assignee }}</span><span v-else class="text-muted">Unassigned</span></td>
            <td class="px-3 py-2.5 text-muted">{{ timeAgo(b.createdAt) }}</td>
          </tr>
          <tr v-if="!filtered.length"><td colspan="6" class="px-4 py-10 text-center text-muted">No bugs match these filters.</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
