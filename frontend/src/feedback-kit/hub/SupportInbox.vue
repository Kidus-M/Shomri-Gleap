<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink } from "vue-router";
import { ArrowLeft, CheckCircle2, Clock, Lightbulb, MessageSquare, NotebookPen, RotateCcw, Send, Sparkles, Bug, Zap } from "lucide-vue-next";
import type { Conversation, ConversationStatus, CustomerContext, Macro } from "../types";
import { createFeedbackClient } from "../api";
import Avatar from "./Avatar.vue";
import ReporterBadge from "./ReporterBadge.vue";
import { CONVO_LABEL, IDEA_META, STATUS_META, btnPrimary, btnSecondary, selectClass, timeAgo } from "./ui";

const props = withDefaults(
  defineProps<{ actor: string; team: string[]; bugsPath: string; apiBase?: string }>(),
  { apiBase: "/api/feedback" },
);
const client = createFeedbackClient(props.apiBase);

const list = ref<Conversation[] | null>(null);
const activeId = ref<string | null>(null);
const active = ref<Conversation | null>(null);
const context = ref<CustomerContext | null>(null);
const macros = ref<Macro[]>([]);
const filter = ref<ConversationStatus | "all" | "mine">("open");
const mode = ref<"reply" | "note">("reply");
const draft = ref("");
const sending = ref(false);
const suggesting = ref(false);
const suggestSource = ref<string | null>(null);
const end = ref<HTMLDivElement | null>(null);
let listTimer: ReturnType<typeof setInterval> | undefined;
let threadTimer: ReturnType<typeof setInterval> | undefined;

async function loadList() {
  try { list.value = await client.listConversations(); } catch { /* keep old list */ }
}
onMounted(async () => {
  loadList();
  listTimer = setInterval(loadList, 8000);
  try { macros.value = await client.listMacros(); } catch { /* optional */ }
});
onBeforeUnmount(() => {
  clearInterval(listTimer);
  clearInterval(threadTimer);
});

watch(activeId, async (id) => {
  clearInterval(threadTimer);
  context.value = null;
  draft.value = "";
  suggestSource.value = null;
  if (!id) { active.value = null; return; }
  const load = async () => {
    try { active.value = await client.getConversation(id); } catch { /* retry */ }
  };
  await load();
  threadTimer = setInterval(load, 5000);
  try { context.value = await client.customerContext(id); } catch { /* optional */ }
});
watch(() => active.value?.messages.length, async () => {
  await nextTick();
  end.value?.scrollIntoView({ block: "end" });
});

const shown = computed(() =>
  (list.value ?? []).filter((c) =>
    filter.value === "all" ? true : filter.value === "mine" ? c.assignee === props.actor && c.status !== "closed" : c.status === filter.value,
  ),
);
const counts = computed(() => ({
  open: (list.value ?? []).filter((c) => c.status === "open").length,
  mine: (list.value ?? []).filter((c) => c.assignee === props.actor && c.status !== "closed").length,
}));

function waitingFor(c: Conversation) {
  const lastUser = [...c.messages].reverse().find((m) => m.from === "user");
  const lastAgent = [...c.messages].reverse().find((m) => m.from === "agent");
  if (c.status !== "open" || !lastUser || (lastAgent && lastAgent.at > lastUser.at)) return null;
  const minutes = (Date.now() - new Date(lastUser.at).getTime()) / 60000;
  return { label: minutes < 60 ? `${Math.max(1, Math.round(minutes))}m` : `${Math.round(minutes / 60)}h`, late: minutes > 60 };
}

function insertMacro(id: string) {
  const m = macros.value.find((x) => x.id === id);
  if (!m || !active.value) return;
  const text = m.body.replace(/\{first_name\}/g, active.value.user.name.split(" ")[0]);
  draft.value = draft.value.trim() ? `${draft.value.trim()}\n\n${text}` : text;
  mode.value = "reply";
}
async function suggest() {
  if (!active.value) return;
  suggesting.value = true;
  try {
    const s = await client.suggestReply(active.value.id);
    draft.value = s.text;
    suggestSource.value = s.source;
    mode.value = "reply";
  } finally {
    suggesting.value = false;
  }
}
async function send() {
  if (!active.value || !draft.value.trim()) return;
  sending.value = true;
  try {
    active.value = mode.value === "note"
      ? await client.addInternalNote(active.value.id, draft.value.trim())
      : await client.agentReply(active.value.id, draft.value.trim());
    draft.value = "";
    suggestSource.value = null;
    loadList();
  } finally {
    sending.value = false;
  }
}
async function patch(body: Partial<Pick<Conversation, "status" | "assignee" | "tags">>) {
  if (!active.value) return;
  active.value = await client.updateConversation(active.value.id, body);
  loadList();
}
function onKey(e: KeyboardEvent) {
  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
    e.preventDefault();
    send();
  }
}
</script>

<template>
  <div class="grid min-h-[600px] flex-1 overflow-hidden rounded-xl border border-line bg-white md:grid-cols-[300px_minmax(0,1fr)] xl:grid-cols-[300px_minmax(0,1fr)_260px]">
    <!-- Conversation list -->
    <div :class="['min-h-0 flex-col border-line md:border-r', activeId ? 'hidden md:flex' : 'flex']">
      <div class="flex flex-wrap gap-1 border-b border-line p-2" role="group" aria-label="Filter conversations">
        <button
          v-for="f in (['open', 'mine', 'waiting', 'closed', 'all'] as const)"
          :key="f"
          type="button"
          :aria-pressed="filter === f"
          class="h-8 rounded-lg px-2.5 text-[13px] text-ink-2 hover:bg-canvas aria-pressed:bg-canvas aria-pressed:font-semibold aria-pressed:text-ink"
          @click="filter = f"
        >
          {{ f === "all" ? "All" : f === "mine" ? "Mine" : CONVO_LABEL[f] }}
          <span v-if="f === 'open' || f === 'mine'" class="tabular-nums text-muted">{{ counts[f] }}</span>
        </button>
      </div>
      <ul class="min-h-0 flex-1 overflow-y-auto">
        <li v-if="!list" class="p-4 text-sm text-muted">Loading conversations…</li>
        <li v-else-if="!shown.length" class="p-6 text-center text-sm text-muted">Nothing here. You're all caught up.</li>
        <li v-for="c in shown" :key="c.id">
          <button
            type="button"
            :aria-current="activeId === c.id"
            class="flex w-full gap-3 border-b border-line px-3 py-3 text-left hover:bg-canvas/70 aria-[current=true]:bg-pine-50"
            @click="activeId = c.id"
          >
            <Avatar :name="c.user.name" :size="30" />
            <span class="min-w-0 flex-1">
              <span class="flex items-center gap-2">
                <span :class="['truncate text-sm text-ink', c.unreadForAgent ? 'font-semibold' : 'font-medium']">{{ c.user.name }}</span>
                <span
                  v-if="waitingFor(c)"
                  :class="['ml-auto inline-flex shrink-0 items-center gap-0.5 rounded px-1 text-[11.5px] font-semibold', waitingFor(c)!.late ? 'bg-[#fbe4e4] text-[#a12d2d]' : 'bg-canvas text-ink-2']"
                  :title="'Waiting for a reply'"
                ><Clock class="size-3" />{{ waitingFor(c)!.label }}</span>
                <span v-else class="ml-auto shrink-0 text-[12px] text-muted">{{ timeAgo(c.updatedAt) }}</span>
              </span>
              <span class="block truncate text-[13px] text-ink">{{ c.subject }}</span>
              <span v-if="c.tags.length" class="mt-0.5 flex gap-1 overflow-hidden">
                <span v-for="t in c.tags.slice(0, 3)" :key="t" class="shrink-0 rounded bg-canvas px-1.5 text-[11px] text-ink-2">{{ t }}</span>
              </span>
              <span class="flex items-center gap-1.5 text-[12px] text-muted">
                <ReporterBadge :reporter="c.user" compact />
                <span class="truncate">{{ c.assignee ? `Assigned to ${c.assignee}` : "Unassigned" }}</span>
                <span v-if="c.rating" class="shrink-0">· Rated {{ c.rating.score }}/5</span>
              </span>
            </span>
            <span v-if="c.unreadForAgent" class="mt-1 size-2 shrink-0 rounded-full bg-chat" aria-label="Unread" />
          </button>
        </li>
      </ul>
    </div>

    <!-- Thread -->
    <div :class="['min-h-0 flex-col', activeId ? 'flex' : 'hidden md:flex']">
      <div v-if="!active" class="grid flex-1 place-items-center p-8 text-center text-sm text-muted">Pick a conversation to read and reply.</div>
      <template v-else>
        <header class="flex flex-wrap items-center gap-2 border-b border-line px-4 py-3">
          <button type="button" class="md:hidden" aria-label="Back to conversations" @click="activeId = null"><ArrowLeft class="size-5" /></button>
          <div class="min-w-0 flex-1">
            <h2 class="truncate font-semibold text-ink">{{ active.subject }}</h2>
            <p class="flex flex-wrap items-center gap-1.5 text-[12.5px] text-muted">
              <span class="truncate">{{ active.user.name }} · {{ CONVO_LABEL[active.status] }}</span>
              <span
                v-for="t in active.tags"
                :key="t"
                :class="['inline-flex items-center gap-0.5 rounded px-1.5 py-px text-[11.5px]', active.aiTags?.includes(t) ? 'bg-[#eaecfb] text-chat' : 'bg-canvas text-ink-2']"
                :title="active.aiTags?.includes(t) ? 'Added automatically' : 'Added by your team'"
              ><Sparkles v-if="active.aiTags?.includes(t)" class="size-2.5" />{{ t }}</span>
            </p>
          </div>
          <select :value="active.assignee ?? ''" aria-label="Assignee" :class="[selectClass, 'h-8 max-w-40']" @change="patch({ assignee: ($event.target as HTMLSelectElement).value })">
            <option value="">Unassigned</option>
            <option v-for="t in team" :key="t" :value="t">{{ t === actor ? `${t} (me)` : t }}</option>
          </select>
          <button v-if="active.status === 'closed'" type="button" :class="[btnSecondary, 'h-8 px-3']" @click="patch({ status: 'open' })"><RotateCcw class="size-4" /> Reopen</button>
          <button v-else type="button" :class="[btnSecondary, 'h-8 px-3']" @click="patch({ status: 'closed' })"><CheckCircle2 class="size-4" /> Close</button>
        </header>

        <div class="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto bg-canvas/60 p-4">
          <template v-for="m in active.messages" :key="m.id">
            <p v-if="m.from === 'system'" class="self-center rounded-lg bg-white px-3 py-1 text-center text-[12px] text-muted shadow-[0_0_0_1px_var(--color-line)]">{{ m.text }}</p>
            <div v-else-if="m.from === 'note'" class="self-stretch rounded-lg border border-[#f0dca8] bg-[#fdf6e3] px-3.5 py-2 text-sm">
              <div class="mb-0.5 flex items-center gap-1 text-[12px] text-[#87590a]"><NotebookPen class="size-3" /> Internal note by {{ m.authorName }} · {{ timeAgo(m.at) }}</div>
              <p class="whitespace-pre-wrap text-ink">{{ m.text }}</p>
            </div>
            <div v-else :class="['max-w-[78%]', m.from === 'user' ? 'self-start' : 'self-end']">
              <div :class="['mb-0.5 flex items-center gap-1 text-[12px] text-muted', m.from !== 'user' && 'justify-end']">
                <Sparkles v-if="m.from === 'ai'" class="size-3 text-chat" />
                <span class="font-medium text-ink-2">{{ m.from === "ai" ? `${m.authorName} (AI)` : m.authorName }}</span>
                <span>{{ timeAgo(m.at) }}</span>
              </div>
              <a v-if="m.attachment" :href="client.fileUrl(m.attachment)" target="_blank" rel="noreferrer">
                <img :src="client.fileUrl(m.attachment)" alt="Image from the customer" class="mb-1 max-h-56 rounded-lg border border-line" />
              </a>
              <p
                v-if="m.text"
                :class="['whitespace-pre-wrap break-words rounded-2xl px-3.5 py-2 text-sm',
                  m.from === 'user' ? 'rounded-tl-sm border border-line bg-white text-ink' : m.from === 'ai' ? 'rounded-tr-sm bg-[#eaecfb] text-ink' : 'rounded-tr-sm bg-pine-600 text-white']"
              >{{ m.text }}</p>
            </div>
          </template>
          <p v-if="active.rating" class="self-center rounded-lg bg-white px-3 py-1.5 text-center text-[12.5px] text-ink-2 shadow-[0_0_0_1px_var(--color-line)]">
            Customer rated this conversation <strong>{{ active.rating.score }}/5</strong><template v-if="active.rating.comment">: “{{ active.rating.comment }}”</template>
          </p>
          <div ref="end" />
        </div>

        <form class="border-t border-line p-3" @submit.prevent="send">
          <div class="mb-2 flex flex-wrap items-center gap-2">
            <div class="flex rounded-lg border border-line p-0.5" role="group" aria-label="Message type">
              <button type="button" :aria-pressed="mode === 'reply'" class="flex h-7 items-center gap-1 rounded-md px-2 text-[13px] text-ink-2 aria-pressed:bg-canvas aria-pressed:font-semibold aria-pressed:text-ink" @click="mode = 'reply'">
                <MessageSquare class="size-3.5" /> Reply
              </button>
              <button type="button" :aria-pressed="mode === 'note'" class="flex h-7 items-center gap-1 rounded-md px-2 text-[13px] text-ink-2 aria-pressed:bg-[#fdf6e3] aria-pressed:font-semibold aria-pressed:text-[#87590a]" @click="mode = 'note'">
                <NotebookPen class="size-3.5" /> Internal note
              </button>
            </div>
            <select v-if="macros.length" aria-label="Insert a saved reply" :class="[selectClass, 'h-8']" value="" @change="insertMacro(($event.target as HTMLSelectElement).value); ($event.target as HTMLSelectElement).value = ''">
              <option value="" disabled>Saved replies…</option>
              <option v-for="m in macros" :key="m.id" :value="m.id">{{ m.title }}</option>
            </select>
            <button type="button" :class="[btnSecondary, 'h-8 px-2.5']" :disabled="suggesting" @click="suggest">
              <Zap class="size-3.5 text-chat" /> {{ suggesting ? "Drafting…" : "Draft with AI" }}
            </button>
            <span v-if="suggestSource" class="text-[12px] text-muted">{{ suggestSource === "ai" ? "Drafted by AI. Check it before sending." : "Drafted from your common questions. Check it before sending." }}</span>
          </div>
          <div class="flex items-end gap-2">
            <textarea
              v-model="draft"
              rows="3"
              :placeholder="mode === 'note' ? 'Only your team sees internal notes.' : `Reply to ${active.user.name.split(' ')[0]}. Ctrl+Enter sends. The AI stops answering once you reply.`"
              aria-label="Message"
              :class="['min-h-11 flex-1 resize-y rounded-lg border px-3 py-2 text-sm focus:outline-none focus:ring-3',
                mode === 'note' ? 'border-[#f0dca8] bg-[#fffbf0] focus:ring-[#f7e7bd]' : 'border-line focus:border-pine-600 focus:ring-pine-100']"
              @keydown="onKey"
            />
            <button type="submit" :disabled="sending || !draft.trim()" :class="[btnPrimary, 'h-11']">
              <Send class="size-4" /> {{ mode === "note" ? "Add note" : "Send reply" }}
            </button>
          </div>
        </form>
      </template>
    </div>

    <!-- Customer context -->
    <aside v-if="active" class="hidden min-h-0 overflow-y-auto border-l border-line p-4 xl:block">
      <div class="mb-4 flex items-center gap-2.5">
        <Avatar :name="active.user.name" :size="36" />
        <div class="min-w-0">
          <div class="truncate font-semibold text-ink">{{ active.user.name }}</div>
          <div v-if="active.user.email" class="truncate text-[12.5px] text-muted">{{ active.user.email }}</div>
        </div>
      </div>
      <div class="-mt-2 mb-4"><ReporterBadge :reporter="active.user" /></div>
      <template v-if="context">
        <h3 class="mb-1.5 flex items-center gap-1.5 text-[12.5px] font-semibold text-ink-2"><Bug class="size-3.5" /> Bugs reported ({{ context.bugs.length }})</h3>
        <p v-if="!context.bugs.length" class="mb-4 text-[13px] text-muted">None</p>
        <ul v-else class="mb-4 space-y-1.5">
          <li v-for="b in context.bugs" :key="b.id" class="text-[13px]">
            <RouterLink :to="`${bugsPath}/${b.id}`" class="text-ink hover:text-pine-700">BUG-{{ b.number }} {{ b.title }}</RouterLink>
            <span class="block text-[12px] text-muted">{{ STATUS_META[b.status].label }} · {{ timeAgo(b.createdAt) }}</span>
          </li>
        </ul>
        <h3 class="mb-1.5 flex items-center gap-1.5 text-[12.5px] font-semibold text-ink-2"><Lightbulb class="size-3.5" /> Ideas ({{ context.ideas.length }})</h3>
        <p v-if="!context.ideas.length" class="mb-4 text-[13px] text-muted">None</p>
        <ul v-else class="mb-4 space-y-1.5">
          <li v-for="i in context.ideas" :key="i.id" class="text-[13px] text-ink">{{ i.title }}<span class="block text-[12px] text-muted">{{ IDEA_META[i.status].label }} · {{ i.votes }} votes</span></li>
        </ul>
        <h3 class="mb-1.5 flex items-center gap-1.5 text-[12.5px] font-semibold text-ink-2"><MessageSquare class="size-3.5" /> Other conversations ({{ context.conversations.length }})</h3>
        <p v-if="!context.conversations.length" class="text-[13px] text-muted">None</p>
        <ul v-else class="space-y-1.5">
          <li v-for="c in context.conversations" :key="c.id">
            <button type="button" class="text-left text-[13px] text-ink hover:text-pine-700" @click="activeId = c.id">{{ c.subject }}</button>
            <span class="block text-[12px] text-muted">{{ CONVO_LABEL[c.status] }} · {{ timeAgo(c.updatedAt) }}</span>
          </li>
        </ul>
      </template>
    </aside>
  </div>
</template>
