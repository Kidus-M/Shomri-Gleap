<script setup lang="ts">
import { RouterLink } from "vue-router";
defineProps<{ title: string; subtitle: string }>();
</script>

<template>
  <div class="grid min-h-full bg-[#fbfcfd] lg:grid-cols-[1fr_minmax(0,0.9fr)]">
    <div class="flex flex-col px-4 py-8 sm:px-10">
      <RouterLink to="/" class="flex items-center gap-2.5 self-start" aria-label="Shomri home">
        <span class="grid size-8 place-items-center rounded-lg bg-pine-600 text-[15px] font-bold text-white">S</span>
        <span class="text-[17px] font-semibold tracking-tight text-ink">Shomri</span>
      </RouterLink>
      <div class="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center py-12">
        <h1 class="text-[28px] font-semibold tracking-tight text-ink">{{ title }}</h1>
        <p class="mt-1.5 text-ink-2">{{ subtitle }}</p>
        <div class="mt-8"><slot /></div>
      </div>
    </div>
    <aside class="relative hidden overflow-hidden bg-[#141b29] lg:block" aria-hidden="true">
      <div class="absolute inset-0 grid place-items-center p-12">
        <div class="w-full max-w-sm space-y-3">
          <div v-for="(row, i) in [['SH-20931', 'Delivered', 'Addis Ababa'], ['SH-20930', 'In transit', 'Amhara'], ['SH-20929', 'Packing', 'Oromia'], ['SH-20927', 'Delayed', 'Amhara']]" :key="row[0]"
               :class="['flex items-center gap-3 rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-sm', i === 3 && 'border-[#f0c46a]/40']">
            <span class="font-medium tabular-nums text-white">{{ row[0] }}</span>
            <span class="text-[#8a95aa]">{{ row[2] }}</span>
            <span :class="['ml-auto rounded px-1.5 py-0.5 text-[12px] font-semibold', row[1] === 'Delayed' ? 'bg-[#f0c46a]/20 text-[#f5d48f]' : 'bg-[#5fd0b8]/15 text-[#8fe0cd]']">{{ row[1] }}</span>
          </div>
          <p class="pt-6 text-[15px] leading-relaxed text-[#c3cad8]">Every order, every warehouse, one clear view.</p>
        </div>
      </div>
    </aside>
  </div>
</template>
