<script setup lang="ts">
import { ref } from "vue";
import { Calculator } from "lucide-vue-next";
import AppPanel from "@/components/AppPanel.vue";
import PageHeader from "@/components/PageHeader.vue";
import { btn } from "@/components/ui";

const REGIONS = [
  { name: "Addis Ababa", share: 41 }, { name: "Oromia", share: 22 }, { name: "Amhara", share: 17 },
  { name: "Sidama", share: 9 }, { name: "Tigray", share: 6 }, { name: "Other", share: 5 },
];
const margins = ref<{ region: string; margin: number }[] | null>(null);

function recalculate() {
  // Bug on purpose: "Other" has no cost data, which throws an uncaught TypeError.
  const costs: Record<string, { total: number }> = { "Addis Ababa": { total: 61 }, Oromia: { total: 66 }, Amhara: { total: 70 }, Sidama: { total: 64 }, Tigray: { total: 72 } };
  margins.value = REGIONS.map((r) => ({ region: r.name, margin: 100 - costs[r.name].total }));
}
</script>

<template>
  <PageHeader title="Analytics" description="Where revenue comes from and how much each region keeps after costs.">
    <template #actions><button type="button" :class="btn.secondary" @click="recalculate"><Calculator class="size-4" /> Recalculate margins</button></template>
  </PageHeader>
  <div class="grid gap-5 lg:grid-cols-2">
    <AppPanel title="Revenue by region">
      <ul class="space-y-3 p-4">
        <li v-for="r in REGIONS" :key="r.name" class="text-sm">
          <div class="mb-1 flex justify-between"><span class="text-ink">{{ r.name }}</span><span class="tabular-nums text-ink-2">{{ r.share }}%</span></div>
          <div class="h-2 rounded-full bg-canvas"><div class="h-2 rounded-full bg-pine-600" :style="{ width: `${r.share}%` }" /></div>
        </li>
      </ul>
    </AppPanel>
    <AppPanel title="Margin by region">
      <ul v-if="margins" class="divide-y divide-line">
        <li v-for="m in margins" :key="m.region" class="flex justify-between px-4 py-2.5 text-sm"><span>{{ m.region }}</span><span class="tabular-nums">{{ m.margin }}%</span></li>
      </ul>
      <p v-else class="p-6 text-sm text-muted">Margins are calculated on request. Click “Recalculate margins” to run them.</p>
    </AppPanel>
  </div>
</template>
