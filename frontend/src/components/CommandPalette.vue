<script lang="ts">
import type { Component } from "vue";
export interface PageLink {
  href: string;
  label: string;
  icon: Component;
}
</script>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import { Bug, CornerDownLeft, FileQuestion, FileText, Lightbulb, MessageCircle, Search } from "lucide-vue-next";
import { openFeedback } from "@/feedback-kit/widget/open";
import { createFeedbackClient } from "@/feedback-kit/api";
import type { BugReport, Faq } from "@/feedback-kit/types";

const props = defineProps<{ open: boolean; pages: PageLink[]; staff?: boolean }>();
const emit = defineEmits<{ close: []; navigate: [href: string] }>();

interface Result {
  id: string;
  group: string;
  label: string;
  hint?: string;
  icon: Component;
  run: () => void;
}

const client = createFeedbackClient();
const query = ref("");
const index = ref(0);
const bugs = ref<BugReport[]>([]);
const faqs = ref<Faq[]>([]);
const input = ref<HTMLInputElement | null>(null);

watch(() => props.open, async (o) => {
  if (!o) return;
  query.value = "";
  index.value = 0;
  await nextTick();
  input.value?.focus();
  if (props.staff) client.listBugs().then((b) => (bugs.value = b)).catch(() => {});
  client.listFaqs().then((f) => (faqs.value = f)).catch(() => {});
});
watch(query, () => (index.value = 0));

const results = computed<Result[]>(() => {
  const q = query.value.trim().toLowerCase();
  const match = (s: string) => !q || s.toLowerCase().includes(q);
  const done = (fn: () => void) => () => {
    emit("close");
    fn();
  };
  const pages = props.pages.map((p) => ({ id: `p-${p.href}`, group: "Go to", label: p.label, icon: p.icon, run: done(() => emit("navigate", p.href)) }));
  const actions: Result[] = [
    { id: "a-bug", group: "Actions", label: "Report a problem", icon: Bug, run: done(() => openFeedback("bug")) },
    { id: "a-idea", group: "Actions", label: "Share feedback", icon: Lightbulb, run: done(() => openFeedback("idea")) },
    { id: "a-chat", group: "Actions", label: "Contact support", icon: MessageCircle, run: done(() => openFeedback("support")) },
    { id: "a-help", group: "Actions", label: "Browse common questions", icon: FileQuestion, run: done(() => openFeedback("help")) },
  ];
  const bugResults = bugs.value.map((b) => ({
    id: `b-${b.id}`, group: "Bugs", label: b.title, hint: `BUG-${b.number}`, icon: FileText, run: done(() => emit("navigate", `/app/feedback/bugs/${b.id}`)),
  }));
  const faqResults = faqs.value.map((f) => ({ id: `f-${f.id}`, group: "Common questions", label: f.question, icon: FileQuestion, run: done(() => openFeedback("help")) }));
  return [
    ...pages.filter((r) => match(r.label)),
    ...actions.filter((r) => match(r.label)),
    ...(q ? bugResults.filter((r) => match(`${r.hint} ${r.label}`)).slice(0, 6) : []),
    ...(q ? faqResults.filter((r) => match(r.label)).slice(0, 4) : []),
  ];
});

function onKey(e: KeyboardEvent) {
  if (e.key === "Escape") emit("close");
  else if (e.key === "ArrowDown") {
    e.preventDefault();
    index.value = Math.min(index.value + 1, results.value.length - 1);
  } else if (e.key === "ArrowUp") {
    e.preventDefault();
    index.value = Math.max(index.value - 1, 0);
  } else if (e.key === "Enter") results.value[index.value]?.run();
}
</script>

<template>
  <div v-if="open" class="fixed inset-0 z-[60] flex items-start justify-center bg-[#0d121c]/40 px-4 pt-[12vh]" @mousedown.self="emit('close')">
    <div role="dialog" aria-modal="true" aria-label="Search and jump" class="w-full max-w-lg overflow-hidden rounded-xl bg-white shadow-[0_24px_70px_-12px_rgba(13,18,28,0.45)]">
      <div class="flex items-center gap-2 border-b border-line px-3">
        <Search class="size-4 text-muted" />
        <input
          ref="input"
          v-model="query"
          placeholder="Search pages, actions, bugs and questions"
          aria-label="Search"
          class="h-12 flex-1 bg-transparent text-[15px] outline-none placeholder:text-muted"
          @keydown="onKey"
        />
      </div>
      <ul class="max-h-[50vh] overflow-y-auto p-1.5" role="listbox" aria-label="Results">
        <li v-if="!results.length" class="px-3 py-8 text-center text-sm text-muted">Nothing matches “{{ query }}”.</li>
        <li v-for="(r, i) in results" :key="r.id">
          <div v-if="i === 0 || results[i - 1].group !== r.group" class="px-2.5 pb-1 pt-2 text-[12px] font-medium text-muted">{{ r.group }}</div>
          <button
            type="button"
            role="option"
            :aria-selected="i === index"
            class="flex h-10 w-full items-center gap-3 rounded-lg px-2.5 text-left text-sm text-ink aria-selected:bg-canvas"
            @mouseenter="index = i"
            @click="r.run"
          >
            <component :is="r.icon" class="size-4 shrink-0 text-ink-2" />
            <span class="truncate">{{ r.label }}</span>
            <span v-if="r.hint" class="shrink-0 text-[12px] tabular-nums text-muted">{{ r.hint }}</span>
            <CornerDownLeft v-if="i === index" class="ml-auto size-3.5 shrink-0 text-muted" />
          </button>
        </li>
      </ul>
    </div>
  </div>
</template>
