<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink, RouterView, useRoute, useRouter } from "vue-router";
import {
  BarChart3, BookOpen, Bug, ChevronsLeft, ChevronsRight, CircleHelp, Gauge, Inbox, LayoutDashboard, Lightbulb, LogOut, Menu, Package, Search, Settings, Users, X,
} from "lucide-vue-next";
import { openFeedback } from "@/feedback-kit/widget/open";
import { createFeedbackClient } from "@/feedback-kit/api";
import type { HubStats } from "@/feedback-kit/types";
import CommandPalette, { type PageLink } from "./CommandPalette.vue";
import { signOut, useAuth } from "@/auth";

interface NavItem extends PageLink {
  badge?: keyof HubStats;
  exact?: boolean;
}

const ALL_NAV: { title: string; staff?: boolean; items: NavItem[] }[] = [
  {
    title: "Workspace",
    items: [
      { href: "/app", label: "Dashboard", icon: LayoutDashboard, exact: true },
      { href: "/app/users", label: "Users", icon: Users },
      { href: "/app/orders", label: "Orders", icon: Package },
      { href: "/app/analytics", label: "Analytics", icon: BarChart3 },
    ],
  },
  {
    title: "Feedback hub",
    staff: true,
    items: [
      { href: "/app/feedback", label: "Overview", icon: Gauge, exact: true },
      { href: "/app/feedback/bugs", label: "Bugs", icon: Bug, badge: "openBugs" },
      { href: "/app/feedback/ideas", label: "Ideas", icon: Lightbulb, badge: "newIdeas" },
      { href: "/app/feedback/inbox", label: "Support inbox", icon: Inbox, badge: "unreadConversations" },
      { href: "/app/feedback/help", label: "Help content", icon: BookOpen },
    ],
  },
];
const { user, isStaff } = useAuth();
// The Feedback hub is for staff; members see only the workspace.
const NAV = computed(() => ALL_NAV.filter((g) => !g.staff || isStaff.value));
const ALL_PAGES = computed<PageLink[]>(() => [...NAV.value.flatMap((g) => g.items), { href: "/app/settings", label: "Settings", icon: Settings }]);
const initials = computed(() => (user.value?.name ?? "?").split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase());
const subtitle = computed(() => user.value?.title ?? (user.value?.role === "staff" ? "Staff" : "Member"));

const route = useRoute();
const router = useRouter();
const client = createFeedbackClient();
const mode = ref<"expanded" | "collapsed">("expanded");
const peek = ref(false);
const mobileOpen = ref(false);
const paletteOpen = ref(false);
const stats = ref<HubStats | null>(null);
let peekTimer: ReturnType<typeof setTimeout> | undefined;
let statsTimer: ReturnType<typeof setInterval> | undefined;

const collapsed = computed(() => mode.value === "collapsed");
const showLabels = computed(() => !collapsed.value || peek.value);
const isActive = (item: { href: string; exact?: boolean }) =>
  item.exact ? route.path === item.href : route.path === item.href || route.path.startsWith(`${item.href}/`);

function toggleMode() {
  peek.value = false;
  mode.value = collapsed.value ? "expanded" : "collapsed";
  try { localStorage.setItem("shomri-sidebar", mode.value); } catch { /* storage blocked */ }
}
function onRailEnter() {
  if (collapsed.value) peekTimer = setTimeout(() => (peek.value = true), 280);
}
function onRailLeave() {
  clearTimeout(peekTimer);
  peek.value = false;
}
function onKey(e: KeyboardEvent) {
  const t = e.target as HTMLElement | null;
  const typing = !!t && (t.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(t.tagName));
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    paletteOpen.value = !paletteOpen.value;
  } else if (e.key === "[" && !typing && !e.metaKey && !e.ctrlKey) {
    toggleMode();
  }
}
async function loadStats() {
  if (!isStaff.value) return;
  try { stats.value = await client.stats(); } catch { /* API offline */ }
}
async function doSignOut() {
  await signOut();
  router.replace("/");
}

onMounted(() => {
  let saved: string | null = null;
  try { saved = localStorage.getItem("shomri-sidebar"); } catch { /* storage blocked */ }
  if (saved === "expanded" || saved === "collapsed") mode.value = saved;
  else if (window.innerWidth < 1200) mode.value = "collapsed";
  window.addEventListener("keydown", onKey);
  loadStats();
  statsTimer = setInterval(loadStats, 15_000);
});
onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKey);
  clearInterval(statsTimer);
});
watch(() => route.path, () => {
  mobileOpen.value = false;
  loadStats();
});

function reportProblem() {
  mobileOpen.value = false;
  openFeedback("bug");
}
</script>

<template>
  <div class="flex h-full">
    <!-- Desktop and tablet: a rail that expands, collapses and peeks on hover -->
    <div :class="['relative hidden shrink-0 transition-[width] duration-200 ease-out md:block', collapsed ? 'w-[68px]' : 'w-[248px]']">
      <aside
        :class="['absolute inset-y-0 left-0 z-30 flex flex-col bg-[#141b29] transition-[width,box-shadow] duration-200 ease-out',
          showLabels ? 'w-[248px]' : 'w-[68px]', collapsed && peek && 'shadow-[12px_0_40px_-12px_rgba(0,0,0,0.45)]']"
        @mouseenter="onRailEnter"
        @mouseleave="onRailLeave"
      >
        <template v-for="labels in [showLabels]" :key="String(labels)">
          <div :class="['flex h-14 shrink-0 items-center gap-2.5', labels ? 'px-4' : 'justify-center']">
            <span class="grid size-8 shrink-0 place-items-center rounded-lg bg-pine-600 text-[15px] font-bold text-white">S</span>
            <span v-if="labels" class="truncate text-[15px] font-semibold tracking-tight text-white">Shomri Admin</span>
          </div>
          <nav aria-label="Main" class="flex-1 overflow-y-auto overflow-x-hidden px-2.5 py-2">
            <div v-for="group in NAV" :key="group.title" class="mb-4">
              <div v-if="labels" class="px-2.5 pb-1.5 text-[12px] font-medium text-[#8a95aa]">{{ group.title }}</div>
              <div v-else class="mx-auto mb-2 h-px w-6 bg-white/10" aria-hidden="true" />
              <ul class="space-y-0.5">
                <li v-for="item in group.items" :key="item.href">
                  <RouterLink
                    :to="item.href"
                    :aria-current="isActive(item) ? 'page' : undefined"
                    :title="labels ? undefined : item.label"
                    :class="['relative flex h-9 items-center gap-3 rounded-lg text-sm transition-colors', labels ? 'px-2.5' : 'justify-center',
                      isActive(item) ? 'bg-white/10 font-medium text-white' : 'text-[#c3cad8] hover:bg-white/6 hover:text-white']"
                  >
                    <span v-if="isActive(item)" class="absolute -left-2.5 top-1.5 bottom-1.5 w-[3px] rounded-r bg-[#5fd0b8]" aria-hidden="true" />
                    <component :is="item.icon" class="size-[18px] shrink-0" />
                    <span v-if="labels" class="truncate">{{ item.label }}</span>
                    <template v-if="item.badge && stats?.[item.badge]">
                      <span v-if="labels" class="ml-auto rounded-md bg-white/10 px-1.5 text-[11.5px] font-semibold tabular-nums text-white">{{ stats[item.badge] }}</span>
                      <span v-else class="absolute right-2 top-1.5 size-2 rounded-full bg-[#ff7a7a] ring-2 ring-[#141b29]" :aria-label="`${stats[item.badge]} new`" />
                    </template>
                  </RouterLink>
                </li>
              </ul>
            </div>
          </nav>
          <div class="space-y-0.5 border-t border-white/8 px-2.5 py-2.5">
            <RouterLink
              to="/app/settings"
              :title="labels ? undefined : 'Settings'"
              :class="['flex h-9 items-center gap-3 rounded-lg text-sm', labels ? 'px-2.5' : 'justify-center',
                route.path === '/app/settings' ? 'bg-white/10 font-medium text-white' : 'text-[#c3cad8] hover:bg-white/6 hover:text-white']"
            ><Settings class="size-[18px] shrink-0" /><span v-if="labels">Settings</span></RouterLink>
            <button
              type="button"
              :title="labels ? undefined : 'Report a problem'"
              :class="['flex h-9 w-full items-center gap-3 rounded-lg text-sm text-[#c3cad8] hover:bg-white/6 hover:text-white', labels ? 'px-2.5' : 'justify-center']"
              @click="reportProblem"
            ><Bug class="size-[18px] shrink-0" /><span v-if="labels" class="truncate">Report a problem</span></button>
            <div :class="['mt-2 flex items-center gap-2.5 rounded-lg py-1.5', labels ? 'px-2' : 'justify-center']">
              <span class="grid size-8 shrink-0 place-items-center rounded-full bg-[#2b3a52] text-[12px] font-semibold text-white">{{ initials }}</span>
              <span v-if="labels" class="min-w-0 text-[13px] leading-tight">
                <span class="block truncate font-medium text-white">{{ user?.name }}</span>
                <span class="block truncate text-[#8a95aa]">{{ subtitle }}</span>
              </span>
              <button v-if="labels" type="button" class="ml-auto grid size-8 shrink-0 place-items-center rounded-lg text-[#c3cad8] hover:bg-white/10 hover:text-white" aria-label="Sign out" title="Sign out" @click="doSignOut">
                <LogOut class="size-4" />
              </button>
            </div>
          </div>
        </template>
        <button
          type="button"
          :aria-label="collapsed ? 'Pin sidebar open' : 'Collapse sidebar'"
          :title="`${collapsed ? 'Pin open' : 'Collapse'} ( [ )`"
          class="absolute -right-3 top-[18px] grid size-6 place-items-center rounded-full border border-line bg-white text-ink-2 shadow-sm hover:text-ink"
          @click="toggleMode"
        >
          <ChevronsRight v-if="collapsed" class="size-3.5" /><ChevronsLeft v-else class="size-3.5" />
        </button>
      </aside>
    </div>

    <!-- Phone: slide-out drawer -->
    <div v-if="mobileOpen" class="fixed inset-0 z-40 bg-[#0d121c]/50 md:hidden" aria-hidden="true" @click="mobileOpen = false" />
    <aside
      :class="['fixed inset-y-0 left-0 z-50 flex w-[272px] flex-col bg-[#141b29] transition-transform duration-200 md:hidden', mobileOpen ? 'translate-x-0' : '-translate-x-full']"
      :aria-hidden="!mobileOpen"
      :inert="!mobileOpen"
    >
      <button type="button" aria-label="Close menu" class="absolute right-3 top-3.5 grid size-8 place-items-center rounded-lg text-[#c3cad8] hover:bg-white/10" @click="mobileOpen = false">
        <X class="size-5" />
      </button>
      <div class="flex h-14 shrink-0 items-center gap-2.5 px-4">
        <span class="grid size-8 place-items-center rounded-lg bg-pine-600 text-[15px] font-bold text-white">S</span>
        <span class="text-[15px] font-semibold text-white">Shomri Admin</span>
      </div>
      <nav aria-label="Main" class="flex-1 overflow-y-auto px-2.5 py-2">
        <div v-for="group in NAV" :key="group.title" class="mb-4">
          <div class="px-2.5 pb-1.5 text-[12px] font-medium text-[#8a95aa]">{{ group.title }}</div>
          <RouterLink
            v-for="item in group.items"
            :key="item.href"
            :to="item.href"
            :class="['flex h-10 items-center gap-3 rounded-lg px-2.5 text-sm', isActive(item) ? 'bg-white/10 font-medium text-white' : 'text-[#c3cad8]']"
          >
            <component :is="item.icon" class="size-[18px]" />{{ item.label }}
            <span v-if="item.badge && stats?.[item.badge]" class="ml-auto rounded-md bg-white/10 px-1.5 text-[11.5px] font-semibold text-white">{{ stats[item.badge] }}</span>
          </RouterLink>
        </div>
      </nav>
      <div class="border-t border-white/8 px-2.5 py-2.5">
        <RouterLink to="/app/settings" class="flex h-10 items-center gap-3 rounded-lg px-2.5 text-sm text-[#c3cad8]"><Settings class="size-[18px]" /> Settings</RouterLink>
        <button type="button" class="flex h-10 w-full items-center gap-3 rounded-lg px-2.5 text-sm text-[#c3cad8]" @click="reportProblem"><Bug class="size-[18px]" /> Report a problem</button>
        <button type="button" class="flex h-10 w-full items-center gap-3 rounded-lg px-2.5 text-sm text-[#c3cad8]" @click="doSignOut"><LogOut class="size-[18px]" /> Sign out {{ user?.name.split(" ")[0] }}</button>
      </div>
    </aside>

    <div class="flex min-w-0 flex-1 flex-col">
      <header class="sticky top-0 z-20 flex h-14 shrink-0 items-center gap-3 border-b border-line bg-white/90 px-4 backdrop-blur md:px-6">
        <button type="button" class="grid size-9 place-items-center rounded-lg text-ink-2 hover:bg-canvas md:hidden" aria-label="Open menu" @click="mobileOpen = true">
          <Menu class="size-5" />
        </button>
        <h1 class="truncate text-[15px] font-semibold text-ink">{{ String(route.name ?? "") }}</h1>
        <button
          type="button"
          aria-label="Search or jump to a page"
          class="ml-auto flex h-9 items-center gap-2 rounded-lg border border-line bg-canvas px-2.5 text-sm text-muted hover:border-[#c9ceda] sm:w-full sm:max-w-72 sm:px-3"
          @click="paletteOpen = true"
        >
          <Search class="size-4" />
          <span class="hidden truncate sm:inline">Search or jump to…</span>
          <kbd class="ml-auto hidden rounded border border-line bg-white px-1.5 font-sans text-[11px] text-ink-2 sm:inline">Ctrl K</kbd>
        </button>
        <button type="button" class="grid size-9 shrink-0 place-items-center rounded-lg text-ink-2 hover:bg-canvas" aria-label="Help and feedback" @click="openFeedback('home')">
          <CircleHelp class="size-5" />
        </button>
      </header>
      <main class="flex min-h-0 flex-1 flex-col overflow-y-auto">
        <div class="mx-auto flex w-full max-w-[1400px] flex-1 flex-col px-4 pb-24 pt-5 md:px-6 md:pt-6">
          <RouterView :key="route.path" />
        </div>
      </main>
    </div>

    <CommandPalette :open="paletteOpen" :pages="ALL_PAGES" :staff="isStaff" @close="paletteOpen = false" @navigate="(href) => router.push(href)" />
  </div>
</template>
