<script setup lang="ts">
defineProps<{ title: string; description?: string }>();
</script>

<template>
  <div class="mb-5 flex flex-wrap items-end gap-3">
    <div class="min-w-0 flex-1">
      <h2 class="text-[22px] font-semibold tracking-tight text-ink">{{ title }}</h2>
      <p v-if="description" class="mt-0.5 max-w-[70ch] text-sm text-ink-2">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="flex flex-wrap gap-2"><slot name="actions" /></div>
  </div>
</template>
