<script setup lang="ts">
import { computed, ref } from "vue";
import { Download, RefreshCw } from "lucide-vue-next";
import AppPanel from "@/components/AppPanel.vue";
import PageHeader from "@/components/PageHeader.vue";
import { ORDERS, STATUS_TONE, birr } from "@/components/demo-data";
import { btn } from "@/components/ui";

const REGIONS = ["All regions", ...new Set(ORDERS.map((o) => o.region))];
const region = ref(REGIONS[0]);
const busy = ref<"export" | "sync" | null>(null);
const notice = ref<{ tone: "error" | "ok"; text: string } | null>(null);
const rows = computed(() => ORDERS.filter((o) => region.value === REGIONS[0] || o.region === region.value));

// Both actions fail on purpose so bug reports have real errors to show.
async function exportCsv() {
  busy.value = "export";
  notice.value = null;
  try {
    const body = await (await fetch("/api/demo/orders/export")).json();
    // Bug on purpose: the error response has no `rows`.
    const csv = (body.rows as string[][]).map((r) => r.join(",")).join("\n");
    console.log("Exported", csv.length);
  } catch (err) {
    console.error("Orders export failed", err);
    notice.value = { tone: "error", text: "Export didn't finish. Try again, or report the problem so we can look at it." };
  } finally {
    busy.value = null;
  }
}
async function syncInventory() {
  busy.value = "sync";
  notice.value = null;
  const res = await fetch("/api/demo/inventory/sync");
  busy.value = null;
  if (!res.ok) {
    console.warn(`Inventory sync returned ${res.status}`);
    notice.value = { tone: "error", text: "Inventory sync failed: the warehouse rejected our connection." };
  } else notice.value = { tone: "ok", text: "Inventory is up to date." };
}
</script>

<template>
  <PageHeader title="Orders" description="Every order from the last 7 days across all warehouses.">
    <template #actions>
      <button type="button" :class="btn.secondary" :disabled="!!busy" @click="syncInventory"><RefreshCw :class="['size-4', busy === 'sync' && 'animate-spin']" /> Sync inventory</button>
      <button type="button" :class="btn.primary" :disabled="!!busy" @click="exportCsv"><Download class="size-4" /> {{ busy === "export" ? "Exporting…" : "Export CSV" }}</button>
    </template>
  </PageHeader>
  <p v-if="notice" role="status" :class="['mb-4 rounded-lg px-3.5 py-2.5 text-sm', notice.tone === 'error' ? 'bg-[#fbe4e4] text-[#a12d2d]' : 'bg-pine-50 text-pine-700']">{{ notice.text }}</p>
  <AppPanel :title="`${rows.length} orders`">
    <template #action>
      <select v-model="region" aria-label="Filter by region" class="h-8 rounded-lg border border-line bg-white px-2 text-sm">
        <option v-for="r in REGIONS" :key="r">{{ r }}</option>
      </select>
    </template>
    <div class="overflow-x-auto">
      <table class="w-full min-w-[640px] text-left text-sm">
        <thead class="border-b border-line text-[12.5px] text-muted">
          <tr>
            <th class="px-4 py-2.5 font-medium">Order</th><th class="px-3 py-2.5 font-medium">Customer</th><th class="px-3 py-2.5 font-medium">Region</th>
            <th class="px-3 py-2.5 font-medium">Status</th><th class="px-3 py-2.5 font-medium">Date</th><th class="px-4 py-2.5 text-right font-medium">Total</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="o in rows" :key="o.id" class="border-b border-line last:border-0">
            <td class="px-4 py-2.5 font-medium tabular-nums text-ink">{{ o.id }}</td>
            <td class="px-3 py-2.5 text-ink">{{ o.customer }}</td>
            <td class="px-3 py-2.5 text-ink-2">{{ o.region }}</td>
            <td class="px-3 py-2.5"><span :class="['rounded-md px-1.5 py-0.5 text-[11.5px] font-semibold', STATUS_TONE[o.status]]">{{ o.status }}</span></td>
            <td class="px-3 py-2.5 text-ink-2">{{ o.date }}</td>
            <td class="px-4 py-2.5 text-right tabular-nums text-ink">{{ birr(o.total) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </AppPanel>
</template>
