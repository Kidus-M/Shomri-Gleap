<script setup lang="ts">
defineProps<{ title?: string }>();
</script>

<template>
  <section class="rounded-xl border border-line bg-white">
    <div v-if="title || $slots.action" class="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
      <h3 class="text-sm font-semibold text-ink">{{ title }}</h3>
      <slot name="action" />
    </div>
    <slot />
  </section>
</template>
