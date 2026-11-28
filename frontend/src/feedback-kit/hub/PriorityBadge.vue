<script setup lang="ts">
import type { Priority } from "../types";
import { PRIORITY_META } from "./ui";
defineProps<{ priority: Priority }>();
</script>

<template>
  <span :class="['inline-flex items-center rounded-md px-1.5 py-0.5 text-[11.5px] font-semibold', PRIORITY_META[priority].className]">
    {{ PRIORITY_META[priority].label }}
  </span>
</template>
