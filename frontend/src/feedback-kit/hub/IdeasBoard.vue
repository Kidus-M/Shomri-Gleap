<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import type { Idea, IdeaStatus } from "../types";
import { createFeedbackClient } from "../api";
import Avatar from "./Avatar.vue";
import ReporterBadge from "./ReporterBadge.vue";
import { IDEA_META, timeAgo } from "./ui";

const props = withDefaults(defineProps<{ apiBase?: string }>(), { apiBase: "/api/feedback" });
const client = createFeedbackClient(props.apiBase);
const FILTERS: (IdeaStatus | "all")[] = ["all", "new", "planned", "in_progress", "done", "declined"];
const MOOD = ["", "Frustrating", "Not great", "Okay", "Good", "Love it"];

const ideas = ref<Idea[] | null>(null);
const filter = ref<IdeaStatus | "all">("all");
const sort = ref<"votes" | "newest">("votes");

onMounted(async () => {
  try { ideas.value = await client.listIdeas(); } catch { ideas.value = []; }
});

const shown = computed(() =>
  (ideas.value ?? [])
    .filter((i) => filter.value === "all" || i.status === filter.value)
    .sort((a, b) => (sort.value === "votes" ? b.votes - a.votes : 0) || b.createdAt.localeCompare(a.createdAt)),
);
const rated = computed(() => (ideas.value ?? []).filter((i) => i.rating));
const avg = computed(() => (rated.value.length ? rated.value.reduce((n, i) => n + (i.rating ?? 0), 0) / rated.value.length : null));
const count = (f: IdeaStatus | "all") => (f === "all" ? ideas.value?.length ?? 0 : (ideas.value ?? []).filter((i) => i.status === f).length);

async function setStatus(i: Idea, status: IdeaStatus) {
  i.status = status;
  await client.updateIdea(i.id, { status });
}
</script>

<template>
  <div>
    <div class="mb-4 flex flex-wrap items-center gap-3">
      <div class="flex flex-wrap gap-1" role="group" aria-label="Filter ideas">
        <button
          v-for="f in FILTERS"
          :key="f"
          type="button"
          :aria-pressed="filter === f"
          class="h-8 rounded-lg px-3 text-sm text-ink-2 hover:bg-white aria-pressed:bg-white aria-pressed:font-semibold aria-pressed:text-ink aria-pressed:shadow-[0_0_0_1px_var(--color-line)]"
          @click="filter = f"
        >{{ f === "all" ? "All" : IDEA_META[f].label }} <span class="tabular-nums text-muted">{{ count(f) }}</span></button>
      </div>
      <select v-model="sort" aria-label="Sort ideas" class="h-8 rounded-lg border border-line bg-white px-2 text-sm">
        <option value="votes">Most votes</option>
        <option value="newest">Newest</option>
      </select>
      <p v-if="avg !== null" class="ml-auto text-sm text-ink-2">
        Average experience <strong class="tabular-nums text-ink">{{ avg.toFixed(1) }}</strong> / 5 from {{ rated.length }} rating{{ rated.length > 1 ? "s" : "" }}
      </p>
    </div>
    <p v-if="!ideas" class="text-sm text-muted">Loading ideas…</p>
    <p v-else-if="!shown.length" class="rounded-xl border border-dashed border-line px-4 py-10 text-center text-sm text-muted">No ideas here yet. Ideas sent from the widget show up in this list.</p>
    <ul v-else class="divide-y divide-line overflow-hidden rounded-xl border border-line bg-white">
      <li v-for="i in shown" :key="i.id" class="flex gap-4 p-4">
        <div class="grid w-14 shrink-0 place-items-center rounded-lg border border-line py-1.5 text-center">
          <span class="text-lg font-semibold tabular-nums text-ink">{{ i.votes }}</span>
          <span class="text-[11px] text-muted">vote{{ i.votes === 1 ? "" : "s" }}</span>
        </div>
        <div class="min-w-0 flex-1">
          <p class="font-medium text-ink">{{ i.title }}</p>
          <p v-if="i.message !== i.title" class="mt-0.5 max-w-[72ch] whitespace-pre-wrap text-[14px] leading-relaxed text-ink-2">{{ i.message }}</p>
          <div class="mt-1.5 flex flex-wrap items-center gap-x-2 text-[12.5px] text-muted">
            <Avatar :name="i.reporter.name" :size="18" />
            <span>{{ i.reporter.name }}</span>
            <ReporterBadge :reporter="i.reporter" compact />
            <span>{{ timeAgo(i.createdAt) }}</span>
            <span v-if="i.rating">· Rated {{ i.rating }}/5 ({{ MOOD[i.rating] }})</span>
          </div>
        </div>
        <select
          aria-label="Idea status"
          :value="i.status"
          :class="['h-8 shrink-0 self-start rounded-lg border-0 px-2.5 text-[13px] font-semibold', IDEA_META[i.status].className]"
          @change="setStatus(i, ($event.target as HTMLSelectElement).value as IdeaStatus)"
        >
          <option v-for="(m, s) in IDEA_META" :key="s" :value="s">{{ m.label }}</option>
        </select>
      </li>
    </ul>
  </div>
</template>
