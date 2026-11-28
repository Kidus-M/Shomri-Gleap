<script setup lang="ts">
import { RouterLink } from "vue-router";
</script>

<template>
  <div class="grid flex-1 place-items-center text-center">
    <div>
      <p class="text-lg font-semibold text-ink">This page doesn't exist.</p>
      <RouterLink to="/" class="mt-2 inline-block text-sm font-medium text-pine-700 hover:underline">Go to the dashboard</RouterLink>
    </div>
  </div>
</template>
