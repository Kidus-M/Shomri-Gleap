<script setup lang="ts">
import { onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import type { Overview } from "../types";
import { createFeedbackClient } from "../api";
import PriorityBadge from "./PriorityBadge.vue";
import { IDEA_META, minutesLabel } from "./ui";

const props = withDefaults(defineProps<{ paths: { bugs: string; ideas: string; inbox: string; help: string }; apiBase?: string }>(), { apiBase: "/api/feedback" });
const client = createFeedbackClient(props.apiBase);
const data = ref<Overview | null>(null);
const failed = ref(false);

onMounted(async () => {
  try { data.value = await client.overview(); } catch { failed.value = true; }
});
</script>

<template>
  <p v-if="failed" class="text-sm text-bug">Couldn't load the overview. Is the API running?</p>
  <p v-else-if="!data" class="text-sm text-muted">Loading…</p>
  <div v-else class="space-y-5">
    <dl class="grid gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-2 xl:grid-cols-4">
      <div class="bg-white px-5 py-4">
        <dt class="text-[13px] text-ink-2">Open bugs</dt>
        <dd class="mt-1 text-2xl font-semibold tabular-nums tracking-tight text-ink">{{ data.bugsByStatus.open + data.bugsByStatus.in_progress }}</dd>
        <dd class="mt-0.5 text-[12.5px] text-muted">{{ data.newBugsThisWeek }} new this week · {{ data.unassignedBugs }} unassigned · {{ data.visitorReports }} from visitors</dd>
      </div>
      <div class="bg-white px-5 py-4">
        <dt class="text-[13px] text-ink-2">Conversations needing a reply</dt>
        <dd class="mt-1 text-2xl font-semibold tabular-nums tracking-tight text-ink">{{ data.openConversations }}</dd>
        <dd class="mt-0.5 text-[12.5px] text-muted">{{ data.waitingConversations }} waiting on customers</dd>
      </div>
      <div class="bg-white px-5 py-4">
        <dt class="text-[13px] text-ink-2">Average first response</dt>
        <dd class="mt-1 text-2xl font-semibold tabular-nums tracking-tight text-ink">{{ minutesLabel(data.avgFirstResponseMinutes) }}</dd>
        <dd class="mt-0.5 text-[12.5px] text-muted">Time until a teammate replies</dd>
      </div>
      <div class="bg-white px-5 py-4">
        <dt class="text-[13px] text-ink-2">Customer satisfaction</dt>
        <dd class="mt-1 text-2xl font-semibold tabular-nums tracking-tight text-ink">{{ data.csatAverage ? `${data.csatAverage} / 5` : "—" }}</dd>
        <dd class="mt-0.5 text-[12.5px] text-muted">{{ data.csatCount }} rating{{ data.csatCount === 1 ? "" : "s" }} after closed chats</dd>
      </div>
    </dl>

    <div class="grid gap-5 lg:grid-cols-2">
      <section class="rounded-xl border border-line bg-white">
        <header class="flex items-center justify-between border-b border-line px-4 py-3">
          <h3 class="text-sm font-semibold text-ink">Open bugs by priority</h3>
          <RouterLink :to="paths.bugs" class="text-[13px] font-medium text-pine-700 hover:underline">Open board</RouterLink>
        </header>
        <ul class="space-y-3 p-4">
          <li v-for="(n, p) in data.bugsByPriority" :key="p" class="flex items-center gap-3 text-sm">
            <span class="w-20"><PriorityBadge :priority="p" /></span>
            <span class="h-2 flex-1 rounded-full bg-canvas">
              <span class="block h-2 rounded-full bg-ink-2" :style="{ width: `${Math.max(n ? 6 : 0, (n / Math.max(1, ...Object.values(data.bugsByPriority))) * 100)}%` }" />
            </span>
            <span class="w-6 text-right tabular-nums text-ink">{{ n }}</span>
          </li>
        </ul>
      </section>

      <section class="rounded-xl border border-line bg-white">
        <header class="border-b border-line px-4 py-3"><h3 class="text-sm font-semibold text-ink">Requests failing in open bugs</h3></header>
        <ul v-if="data.topFailingRequests.length" class="divide-y divide-line">
          <li v-for="r in data.topFailingRequests" :key="r.path" class="flex items-center gap-3 px-4 py-2.5 text-sm">
            <code class="min-w-0 flex-1 truncate font-mono text-[12.5px] text-ink">{{ r.path }}</code>
            <span class="text-muted">{{ r.bugs }} bug{{ r.bugs === 1 ? "" : "s" }}</span>
          </li>
        </ul>
        <p v-else class="p-4 text-sm text-muted">No failing requests in open bugs.</p>
      </section>

      <section class="rounded-xl border border-line bg-white">
        <header class="flex items-center justify-between border-b border-line px-4 py-3">
          <h3 class="text-sm font-semibold text-ink">Most wanted ideas</h3>
          <RouterLink :to="paths.ideas" class="text-[13px] font-medium text-pine-700 hover:underline">All ideas</RouterLink>
        </header>
        <ul class="divide-y divide-line">
          <li v-for="i in data.topIdeas" :key="i.id" class="flex items-center gap-3 px-4 py-2.5 text-sm">
            <span class="w-10 text-right font-semibold tabular-nums text-ink">{{ i.votes }}</span>
            <span class="min-w-0 flex-1 truncate text-ink">{{ i.title }}</span>
            <span :class="['rounded-md px-1.5 py-0.5 text-[11.5px] font-semibold', IDEA_META[i.status].className]">{{ IDEA_META[i.status].label }}</span>
          </li>
        </ul>
      </section>

      <section class="rounded-xl border border-line bg-white">
        <header class="flex items-center justify-between border-b border-line px-4 py-3">
          <h3 class="text-sm font-semibold text-ink">Most read common questions</h3>
          <RouterLink :to="paths.help" class="text-[13px] font-medium text-pine-700 hover:underline">Edit</RouterLink>
        </header>
        <ul class="divide-y divide-line">
          <li v-for="f in data.topFaqs" :key="f.id" class="flex items-center gap-3 px-4 py-2.5 text-sm">
            <span class="min-w-0 flex-1 truncate text-ink">{{ f.question }}</span>
            <span class="shrink-0 tabular-nums text-muted">{{ f.views }} views</span>
            <span v-if="f.helpful + f.notHelpful" :class="['w-11 shrink-0 text-right tabular-nums', f.helpful >= f.notHelpful ? 'text-pine-700' : 'text-bug']">
              {{ Math.round((f.helpful / (f.helpful + f.notHelpful)) * 100) }}%
            </span>
            <span v-else class="w-11 shrink-0" />
          </li>
        </ul>
      </section>
    </div>
  </div>
</template>
