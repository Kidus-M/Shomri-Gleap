<script setup lang="ts">
import { RouterLink } from "vue-router";
import AppPanel from "@/components/AppPanel.vue";
import PageHeader from "@/components/PageHeader.vue";
import { ORDERS, STATUS_TONE, WEEKLY_REVENUE, birr } from "@/components/demo-data";
import { useAuth } from "@/auth";

const { user, isStaff } = useAuth();

const KPIS = [
  { label: "Revenue this week", value: "ETB 288k", change: "+15.7% vs last week", good: true },
  { label: "Orders", value: "1,284", change: "+4.2%", good: true },
  { label: "Active customers", value: "642", change: "−1.1%", good: false },
  { label: "Late deliveries", value: "3.8%", change: "−0.6 pts", good: true },
];
const max = Math.max(...WEEKLY_REVENUE.map((w) => w.value));
</script>

<template>
  <PageHeader :title="`Good afternoon, ${user?.name.split(' ')[0] ?? 'there'}`" description="Here's how orders and deliveries are going this week." />
  <dl class="mb-5 grid gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-2 xl:grid-cols-4">
    <div v-for="k in KPIS" :key="k.label" class="bg-white px-5 py-4">
      <dt class="text-[13px] text-ink-2">{{ k.label }}</dt>
      <dd class="mt-1 text-2xl font-semibold tabular-nums tracking-tight text-ink">{{ k.value }}</dd>
      <dd :class="['mt-0.5 text-[12.5px]', k.good ? 'text-pine-700' : 'text-bug']">{{ k.change }}</dd>
    </div>
  </dl>
  <div class="grid gap-5 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
    <AppPanel title="Weekly revenue">
      <template #action><span class="text-[12.5px] text-muted">Thousands of birr</span></template>
      <div class="px-4 pb-3 pt-5">
        <div class="flex h-52 items-end gap-2 sm:gap-3" role="img" aria-label="Weekly revenue rose from 182 to 288 thousand birr over eight weeks">
          <div v-for="(w, i) in WEEKLY_REVENUE" :key="w.week" class="flex h-full flex-1 flex-col items-center justify-end gap-1.5">
            <span class="text-[11.5px] tabular-nums text-muted">{{ w.value }}</span>
            <div :class="['w-full max-w-12 rounded-t-md', i === WEEKLY_REVENUE.length - 1 ? 'bg-pine-600' : 'bg-pine-100']" :style="{ height: `${(w.value / max) * 80}%` }" />
            <span class="text-[11.5px] text-muted">{{ w.week }}</span>
          </div>
        </div>
      </div>
    </AppPanel>
    <AppPanel title="Recent orders">
      <template #action><RouterLink to="/app/orders" class="text-[13px] font-medium text-pine-700 hover:underline">View all</RouterLink></template>
      <ul class="divide-y divide-line">
        <li v-for="o in ORDERS.slice(0, 5)" :key="o.id" class="flex items-center gap-3 px-4 py-2.5 text-sm">
          <span class="min-w-0 flex-1">
            <span class="block truncate font-medium text-ink">{{ o.customer }}</span>
            <span class="block text-[12.5px] text-muted">{{ o.id }} · {{ o.region }}</span>
          </span>
          <span :class="['rounded-md px-1.5 py-0.5 text-[11.5px] font-semibold', STATUS_TONE[o.status]]">{{ o.status }}</span>
          <span class="w-24 text-right tabular-nums text-ink">{{ birr(o.total) }}</span>
        </li>
      </ul>
    </AppPanel>
  </div>
  <section class="mt-5 flex flex-wrap items-center gap-4 rounded-xl border border-line bg-white px-5 py-4">
    <div class="min-w-0 flex-1">
      <h3 class="font-semibold text-ink">Something not working?</h3>
      <p class="text-sm text-ink-2">Use the chat button in the corner, or press Print Screen, to report it with a screenshot. {{ isStaff ? "Your team sees every report in the Feedback hub." : "You can follow each report under My reports in the help panel." }}</p>
    </div>
    <RouterLink v-if="isStaff" to="/app/feedback" class="inline-flex h-9 items-center rounded-lg border border-line px-3.5 text-sm font-medium text-ink hover:bg-canvas">Open Feedback hub</RouterLink>
  </section>
</template>
