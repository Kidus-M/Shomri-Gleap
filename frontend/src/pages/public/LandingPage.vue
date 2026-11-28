<script setup lang="ts">
import { onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import { Bug, ChevronDown, MessageCircle, PackageCheck, Truck, Warehouse } from "lucide-vue-next";
import PublicHeader from "@/components/PublicHeader.vue";
import { useAuth } from "@/auth";
import { createFeedbackClient } from "@/feedback-kit/api";
import { openFeedback } from "@/feedback-kit/widget/open";
import type { Faq } from "@/feedback-kit/types";

const { user } = useAuth();
const faqs = ref<Faq[]>([]);
const openFaq = ref<string | null>(null);

onMounted(async () => {
  try {
    faqs.value = (await createFeedbackClient().listFaqs()).slice(0, 6);
  } catch { /* the section hides itself */ }
});

// A small, honest picture of the product: today's orders by warehouse.
const BOARD = [
  { warehouse: "Addis Ababa", orders: 412, late: 3, share: 92 },
  { warehouse: "Hawassa", orders: 168, late: 1, share: 64 },
  { warehouse: "Bahir Dar", orders: 131, late: 6, share: 48 },
  { warehouse: "Dire Dawa", orders: 97, late: 0, share: 37 },
];
</script>

<template>
  <div class="min-h-full bg-[#fbfcfd]">
    <PublicHeader />

    <main>
      <!-- Hero -->
      <section class="mx-auto grid max-w-6xl items-center gap-12 px-4 pb-20 pt-14 sm:px-6 lg:grid-cols-[1.05fr_1fr] lg:pt-20">
        <div>
          <h1 class="max-w-[16ch] text-[clamp(2.4rem,5.2vw,3.9rem)] font-semibold leading-[1.04] tracking-[-0.03em] text-ink text-balance">
            Every order, every warehouse, one clear view.
          </h1>
          <p class="mt-5 max-w-[52ch] text-[17px] leading-relaxed text-ink-2">
            Shomri is the operations portal for distributors. Track orders from packing to delivery, see which warehouse is falling behind, and fix problems before customers call.
          </p>
          <div class="mt-8 flex flex-wrap gap-3">
            <RouterLink v-if="user" to="/app" class="inline-flex h-11 items-center rounded-lg bg-pine-600 px-5 text-[15px] font-semibold text-white hover:bg-pine-700">Open the portal</RouterLink>
            <template v-else>
              <RouterLink to="/signup" class="inline-flex h-11 items-center rounded-lg bg-pine-600 px-5 text-[15px] font-semibold text-white hover:bg-pine-700">Create a free account</RouterLink>
              <RouterLink to="/signin" class="inline-flex h-11 items-center rounded-lg border border-line bg-white px-5 text-[15px] font-medium text-ink hover:bg-canvas">Sign in</RouterLink>
            </template>
          </div>
          <p class="mt-4 text-sm text-muted">No card needed. Your team can be set up in an afternoon.</p>
        </div>

        <figure class="rounded-2xl border border-line bg-white p-5 shadow-[0_30px_60px_-30px_rgba(24,32,47,0.35)]" aria-label="Example: today's orders by warehouse">
          <figcaption class="flex items-baseline justify-between gap-3">
            <span class="font-semibold text-ink">Today's orders</span>
            <span class="text-sm tabular-nums text-muted">808 across 4 warehouses</span>
          </figcaption>
          <ul class="mt-5 space-y-4">
            <li v-for="w in BOARD" :key="w.warehouse">
              <div class="mb-1.5 flex items-center justify-between text-sm">
                <span class="text-ink">{{ w.warehouse }}</span>
                <span class="tabular-nums text-ink-2">
                  {{ w.orders }}
                  <span v-if="w.late" class="ml-2 rounded bg-[#fbf1dc] px-1.5 py-0.5 text-[12px] font-semibold text-[#87590a]">{{ w.late }} late</span>
                  <span v-else class="ml-2 rounded bg-pine-50 px-1.5 py-0.5 text-[12px] font-semibold text-pine-700">on time</span>
                </span>
              </div>
              <div class="h-2.5 rounded-full bg-canvas"><div class="h-2.5 rounded-full bg-pine-600" :style="{ width: `${w.share}%` }" /></div>
            </li>
          </ul>
          <div class="mt-6 flex items-center gap-3 rounded-xl bg-canvas px-4 py-3 text-sm text-ink-2">
            <Truck class="size-5 shrink-0 text-pine-600" />
            Bahir Dar has 6 late deliveries. The driver schedule changed at 09:40.
          </div>
        </figure>
      </section>

      <!-- What it does -->
      <section id="features" class="border-y border-line bg-white">
        <div class="mx-auto max-w-6xl px-4 py-20 sm:px-6">
          <h2 class="max-w-[24ch] text-[clamp(1.7rem,3vw,2.3rem)] font-semibold leading-tight tracking-tight text-ink">Built for the people who keep goods moving</h2>
          <div class="mt-12 grid gap-10 md:grid-cols-3">
            <div>
              <PackageCheck class="size-6 text-pine-600" />
              <h3 class="mt-4 font-semibold text-ink">Orders from packing to doorstep</h3>
              <p class="mt-2 leading-relaxed text-ink-2">Every order shows where it is right now. Filter by region, export what you need, and spot delays the moment they start.</p>
            </div>
            <div>
              <Warehouse class="size-6 text-pine-600" />
              <h3 class="mt-4 font-semibold text-ink">Warehouses side by side</h3>
              <p class="mt-2 leading-relaxed text-ink-2">Compare stock, volume and late deliveries across sites. Inventory syncs with each warehouse every 15 minutes.</p>
            </div>
            <div>
              <MessageCircle class="size-6 text-pine-600" />
              <h3 class="mt-4 font-semibold text-ink">Help inside the product</h3>
              <p class="mt-2 leading-relaxed text-ink-2">Answers to common questions, a chat with our team and one-click bug reports are always a button away, even before you sign in.</p>
            </div>
          </div>
        </div>
      </section>

      <!-- Support -->
      <section id="support" class="mx-auto grid max-w-6xl gap-10 px-4 py-20 sm:px-6 lg:grid-cols-2 lg:items-center">
        <div>
          <h2 class="text-[clamp(1.7rem,3vw,2.3rem)] font-semibold leading-tight tracking-tight text-ink">Something broken? Show us.</h2>
          <p class="mt-4 max-w-[52ch] leading-relaxed text-ink-2">
            Press Print Screen or open the help button, circle what looks wrong and tell us what happened. We see exactly what you saw, and you can follow the fix from your account.
          </p>
          <div class="mt-6 flex flex-wrap gap-3">
            <button type="button" class="inline-flex h-10 items-center gap-2 rounded-lg border border-line bg-white px-4 text-sm font-medium text-ink hover:bg-canvas" @click="openFeedback('bug')">
              <Bug class="size-4" /> Report a problem
            </button>
            <button type="button" class="inline-flex h-10 items-center gap-2 rounded-lg border border-line bg-white px-4 text-sm font-medium text-ink hover:bg-canvas" @click="openFeedback('support')">
              <MessageCircle class="size-4" /> Message our team
            </button>
          </div>
        </div>
        <ol class="space-y-3">
          <li v-for="(step, i) in ['Capture the page and circle the problem', 'Say what went wrong in a sentence', 'Follow it under My reports until it’s fixed']" :key="step"
              class="flex items-center gap-4 rounded-xl border border-line bg-white px-5 py-4">
            <span class="grid size-8 shrink-0 place-items-center rounded-full bg-pine-50 text-sm font-semibold tabular-nums text-pine-700">{{ i + 1 }}</span>
            <span class="text-ink">{{ step }}</span>
          </li>
        </ol>
      </section>

      <!-- Common questions, from the same list the help widget uses -->
      <section v-if="faqs.length" id="questions" class="border-t border-line bg-white">
        <div class="mx-auto grid max-w-6xl gap-10 px-4 py-20 sm:px-6 lg:grid-cols-[1fr_1.6fr]">
          <div>
            <h2 class="text-[clamp(1.7rem,3vw,2.3rem)] font-semibold leading-tight tracking-tight text-ink">Common questions</h2>
            <p class="mt-3 text-ink-2">Can't find yours? <button type="button" class="font-medium text-pine-700 hover:underline" @click="openFeedback('help')">Search all answers</button> or ask us in the chat.</p>
          </div>
          <div class="divide-y divide-line border-y border-line">
            <div v-for="f in faqs" :key="f.id">
              <button
                type="button"
                class="flex w-full items-center gap-4 py-4 text-left font-medium text-ink"
                :aria-expanded="openFaq === f.id"
                @click="openFaq = openFaq === f.id ? null : f.id"
              >
                <span class="flex-1">{{ f.question }}</span>
                <ChevronDown :class="['size-4 shrink-0 text-muted transition-transform', openFaq === f.id && 'rotate-180']" />
              </button>
              <p v-if="openFaq === f.id" class="max-w-[68ch] pb-5 leading-relaxed text-ink-2">{{ f.answer }}</p>
            </div>
          </div>
        </div>
      </section>

      <!-- Call to action -->
      <section class="bg-[#141b29]">
        <div class="mx-auto flex max-w-6xl flex-wrap items-center gap-6 px-4 py-14 sm:px-6">
          <h2 class="flex-1 text-[clamp(1.5rem,2.6vw,2rem)] font-semibold tracking-tight text-white">See your operation clearly by Monday.</h2>
          <RouterLink :to="user ? '/app' : '/signup'" class="inline-flex h-11 items-center rounded-lg bg-white px-5 text-[15px] font-semibold text-ink hover:bg-pine-50">
            {{ user ? "Open the portal" : "Create a free account" }}
          </RouterLink>
        </div>
      </section>
    </main>

    <footer class="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-4 py-8 text-sm text-muted sm:px-6">
      <span>© 2026 Shomri</span>
      <a href="/#questions" class="hover:text-ink">Help</a>
      <RouterLink to="/signin" class="hover:text-ink">Sign in</RouterLink>
      <span class="ml-auto">Support: Monday to Friday, 8:00–18:00 EAT</span>
    </footer>
  </div>
</template>
