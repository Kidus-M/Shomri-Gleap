<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { Eye, Pencil, Plus, ThumbsDown, ThumbsUp, Trash2 } from "lucide-vue-next";
import type { Announcement, Faq, Macro } from "../types";
import { createFeedbackClient } from "../api";
import { btnPrimary, btnSecondary, inputClass, timeAgo } from "./ui";

const props = withDefaults(defineProps<{ apiBase?: string }>(), { apiBase: "/api/feedback" });
const client = createFeedbackClient(props.apiBase);

type Tab = "faqs" | "news" | "macros";
const tab = ref<Tab>("faqs");
const faqs = ref<Faq[]>([]);
const news = ref<Announcement[]>([]);
const macros = ref<Macro[]>([]);
const error = ref<string | null>(null);

// One form serves all three tabs.
const editing = ref<string | "new" | null>(null);
const form = ref({ category: "", question: "", answer: "", title: "", body: "", tag: "New" });

onMounted(async () => {
  try {
    [faqs.value, news.value, macros.value] = await Promise.all([client.listFaqs(), client.listAnnouncements(), client.listMacros()]);
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Couldn't load help content.";
  }
});

const categories = computed(() => [...new Set(faqs.value.map((f) => f.category))]);
const grouped = computed(() => categories.value.map((c) => [c, faqs.value.filter((f) => f.category === c)] as const));
const helpfulRate = (f: Faq) => (f.helpful + f.notHelpful ? Math.round((f.helpful / (f.helpful + f.notHelpful)) * 100) : null);

function startNew() {
  editing.value = "new";
  form.value = { category: categories.value[0] ?? "Common issues", question: "", answer: "", title: "", body: "", tag: "New" };
}
function startEdit(f: Faq) {
  editing.value = f.id;
  form.value = { ...form.value, category: f.category, question: f.question, answer: f.answer };
}
function cancel() {
  editing.value = null;
  error.value = null;
}

async function save() {
  error.value = null;
  try {
    if (tab.value === "faqs") {
      const body = { category: form.value.category.trim(), question: form.value.question.trim(), answer: form.value.answer.trim() };
      if (editing.value === "new") faqs.value.push(await client.createFaq(body));
      else {
        const updated = await client.updateFaq(editing.value!, body);
        faqs.value = faqs.value.map((f) => (f.id === updated.id ? updated : f));
      }
    } else if (tab.value === "news") {
      news.value.unshift(await client.createAnnouncement({ title: form.value.title.trim(), body: form.value.body.trim(), tag: form.value.tag.trim() || "New" }));
    } else {
      macros.value.push(await client.createMacro({ title: form.value.title.trim(), body: form.value.body.trim() }));
    }
    editing.value = null;
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Couldn't save.";
  }
}

async function remove(kind: Tab, id: string, label: string) {
  if (!window.confirm(`Delete “${label}”? This can't be undone.`)) return;
  if (kind === "faqs") {
    await client.deleteFaq(id);
    faqs.value = faqs.value.filter((f) => f.id !== id);
  } else if (kind === "news") {
    await client.deleteAnnouncement(id);
    news.value = news.value.filter((n) => n.id !== id);
  } else {
    await client.deleteMacro(id);
    macros.value = macros.value.filter((m) => m.id !== id);
  }
}
const TAB_LABEL: Record<Tab, string> = { faqs: "Common questions", news: "What's new", macros: "Saved replies" };
const ADD_LABEL: Record<Tab, string> = { faqs: "Add question", news: "Post update", macros: "Add saved reply" };
const HINT: Record<Tab, string> = {
  faqs: "Shown at the top of the widget so people can answer themselves. The AI assistant also answers from these.",
  news: "Announcements appear under What's new in the widget, with a dot until people open them.",
  macros: "One-click replies for the support inbox. {first_name} is replaced with the customer's first name.",
};
</script>

<template>
  <div>
    <div class="mb-4 flex flex-wrap items-center gap-3 border-b border-line">
      <div class="flex gap-1" role="tablist" aria-label="Help content">
        <button
          v-for="t in (['faqs', 'news', 'macros'] as Tab[])"
          :key="t"
          role="tab"
          type="button"
          :aria-selected="tab === t"
          class="-mb-px border-b-2 border-transparent px-3 py-2 text-sm text-ink-2 hover:text-ink aria-selected:border-pine-600 aria-selected:font-semibold aria-selected:text-ink"
          @click="tab = t; cancel()"
        >{{ TAB_LABEL[t] }}</button>
      </div>
      <button type="button" :class="[btnPrimary, 'mb-2 ml-auto']" @click="startNew"><Plus class="size-4" /> {{ ADD_LABEL[tab] }}</button>
    </div>
    <p class="mb-4 max-w-[75ch] text-sm text-ink-2">{{ HINT[tab] }}</p>
    <p v-if="error" class="mb-3 rounded-lg bg-[#fbe4e4] px-3 py-2 text-sm text-[#a12d2d]" role="alert">{{ error }}</p>

    <form v-if="editing" class="mb-5 grid gap-3 rounded-xl border border-pine-100 bg-white p-4" @submit.prevent="save">
      <template v-if="tab === 'faqs'">
        <div class="grid gap-3 sm:grid-cols-[220px_minmax(0,1fr)]">
          <label class="text-sm">
            <span class="mb-1 block font-medium">Section</span>
            <input v-model="form.category" list="fk-categories" required :class="inputClass" placeholder="e.g. Common issues" />
            <datalist id="fk-categories"><option v-for="c in categories" :key="c" :value="c" /></datalist>
          </label>
          <label class="text-sm">
            <span class="mb-1 block font-medium">Question</span>
            <input v-model="form.question" required minlength="3" :class="inputClass" placeholder="e.g. Why won't my export download?" />
          </label>
        </div>
        <label class="text-sm">
          <span class="mb-1 block font-medium">Answer</span>
          <textarea v-model="form.answer" required minlength="3" rows="4" :class="inputClass" placeholder="Give the steps in plain words." />
        </label>
      </template>
      <template v-else>
        <div :class="['grid gap-3', tab === 'news' && 'sm:grid-cols-[minmax(0,1fr)_160px]']">
          <label class="text-sm">
            <span class="mb-1 block font-medium">Title</span>
            <input v-model="form.title" required :class="inputClass" />
          </label>
          <label v-if="tab === 'news'" class="text-sm">
            <span class="mb-1 block font-medium">Label</span>
            <select v-model="form.tag" :class="inputClass"><option>New</option><option>Improved</option><option>Fixed</option></select>
          </label>
        </div>
        <label class="text-sm">
          <span class="mb-1 block font-medium">{{ tab === "news" ? "What changed" : "Reply text" }}</span>
          <textarea v-model="form.body" required rows="4" :class="inputClass" />
        </label>
      </template>
      <div class="flex gap-2">
        <button type="submit" :class="btnPrimary">{{ editing === "new" ? ADD_LABEL[tab] : "Save changes" }}</button>
        <button type="button" :class="btnSecondary" @click="cancel">Cancel</button>
      </div>
    </form>

    <div v-if="tab === 'faqs'" class="space-y-5">
      <section v-for="[category, items] in grouped" :key="category">
        <h3 class="mb-2 text-sm font-semibold text-ink-2">{{ category }}</h3>
        <ul class="divide-y divide-line overflow-hidden rounded-xl border border-line bg-white">
          <li v-for="f in items" :key="f.id" class="flex flex-col gap-2 p-4 sm:flex-row sm:items-start">
            <div class="min-w-0 flex-1">
              <p class="font-medium text-ink">{{ f.question }}</p>
              <p class="mt-0.5 line-clamp-2 max-w-[80ch] text-[13.5px] text-ink-2">{{ f.answer }}</p>
            </div>
            <div class="flex shrink-0 items-center gap-3 text-[12.5px] tabular-nums text-muted">
              <span class="inline-flex items-center gap-1" title="Times opened"><Eye class="size-3.5" />{{ f.views }}</span>
              <span class="inline-flex items-center gap-1" title="Found it helpful"><ThumbsUp class="size-3.5" />{{ f.helpful }}</span>
              <span class="inline-flex items-center gap-1" title="Didn't help"><ThumbsDown class="size-3.5" />{{ f.notHelpful }}</span>
              <span v-if="helpfulRate(f) !== null" :class="helpfulRate(f)! < 50 ? 'font-semibold text-bug' : 'text-pine-700'">{{ helpfulRate(f) }}%</span>
              <button type="button" class="rounded p-1 text-ink-2 hover:bg-canvas" :aria-label="`Edit “${f.question}”`" @click="startEdit(f)"><Pencil class="size-4" /></button>
              <button type="button" class="rounded p-1 text-ink-2 hover:bg-canvas hover:text-bug" :aria-label="`Delete “${f.question}”`" @click="remove('faqs', f.id, f.question)"><Trash2 class="size-4" /></button>
            </div>
          </li>
        </ul>
      </section>
      <p v-if="!faqs.length" class="rounded-xl border border-dashed border-line px-4 py-10 text-center text-sm text-muted">Add your first common question, such as what your company does or how to fix a frequent issue.</p>
    </div>

    <ul v-else-if="tab === 'news'" class="divide-y divide-line overflow-hidden rounded-xl border border-line bg-white">
      <li v-for="n in news" :key="n.id" class="flex gap-3 p-4">
        <div class="min-w-0 flex-1">
          <div class="text-[12.5px] text-muted"><span class="mr-1.5 rounded bg-pine-50 px-1.5 py-0.5 font-semibold text-pine-700">{{ n.tag }}</span>{{ timeAgo(n.createdAt) }}</div>
          <p class="mt-1 font-medium text-ink">{{ n.title }}</p>
          <p class="text-[13.5px] text-ink-2">{{ n.body }}</p>
        </div>
        <button type="button" class="self-start rounded p-1 text-ink-2 hover:bg-canvas hover:text-bug" :aria-label="`Delete “${n.title}”`" @click="remove('news', n.id, n.title)"><Trash2 class="size-4" /></button>
      </li>
      <li v-if="!news.length" class="p-8 text-center text-sm text-muted">No announcements yet.</li>
    </ul>

    <ul v-else class="divide-y divide-line overflow-hidden rounded-xl border border-line bg-white">
      <li v-for="m in macros" :key="m.id" class="flex gap-3 p-4">
        <div class="min-w-0 flex-1">
          <p class="font-medium text-ink">{{ m.title }}</p>
          <p class="whitespace-pre-wrap text-[13.5px] text-ink-2">{{ m.body }}</p>
        </div>
        <button type="button" class="self-start rounded p-1 text-ink-2 hover:bg-canvas hover:text-bug" :aria-label="`Delete “${m.title}”`" @click="remove('macros', m.id, m.title)"><Trash2 class="size-4" /></button>
      </li>
      <li v-if="!macros.length" class="p-8 text-center text-sm text-muted">No saved replies yet.</li>
    </ul>
  </div>
</template>
