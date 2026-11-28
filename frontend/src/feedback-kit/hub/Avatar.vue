<script setup lang="ts">
import { computed } from "vue";
const props = withDefaults(defineProps<{ name: string; size?: number }>(), { size: 24 });
const initials = computed(() => props.name.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase());
const hue = computed(() => {
  let h = 0;
  for (const c of props.name) h = (h * 31 + c.charCodeAt(0)) % 360;
  return h;
});
</script>

<template>
  <span
    class="inline-grid shrink-0 place-items-center rounded-full font-semibold text-white"
    :style="{ width: `${size}px`, height: `${size}px`, fontSize: `${size * 0.4}px`, background: `hsl(${hue} 35% 42%)` }"
    aria-hidden="true"
  >{{ initials }}</span>
</template>
