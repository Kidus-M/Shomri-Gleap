<script setup lang="ts">
import { ref } from "vue";
import { RouterLink } from "vue-router";
import { Menu, X } from "lucide-vue-next";
import { useAuth } from "@/auth";

const { user } = useAuth();
const open = ref(false);
</script>

<template>
  <header class="sticky top-0 z-30 border-b border-line/70 bg-[#fbfcfd]/90 backdrop-blur">
    <div class="mx-auto flex h-16 max-w-6xl items-center gap-6 px-4 sm:px-6">
      <RouterLink to="/" class="flex items-center gap-2.5" aria-label="Shomri home">
        <span class="grid size-8 place-items-center rounded-lg bg-pine-600 text-[15px] font-bold text-white">S</span>
        <span class="text-[17px] font-semibold tracking-tight text-ink">Shomri</span>
      </RouterLink>
      <nav aria-label="Site" class="hidden items-center gap-6 text-sm text-ink-2 md:flex">
        <a href="/#features" class="hover:text-ink">What it does</a>
        <a href="/#support" class="hover:text-ink">Support</a>
        <a href="/#questions" class="hover:text-ink">Questions</a>
      </nav>
      <div class="ml-auto hidden items-center gap-2 md:flex">
        <RouterLink v-if="user" to="/app" class="inline-flex h-9 items-center rounded-lg bg-pine-600 px-4 text-sm font-semibold text-white hover:bg-pine-700">Open the portal</RouterLink>
        <template v-else>
          <RouterLink to="/signin" class="inline-flex h-9 items-center rounded-lg px-3.5 text-sm font-medium text-ink hover:bg-canvas">Sign in</RouterLink>
          <RouterLink to="/signup" class="inline-flex h-9 items-center rounded-lg bg-pine-600 px-4 text-sm font-semibold text-white hover:bg-pine-700">Create account</RouterLink>
        </template>
      </div>
      <button type="button" class="ml-auto grid size-10 place-items-center rounded-lg text-ink-2 hover:bg-canvas md:hidden" :aria-expanded="open" aria-label="Menu" @click="open = !open">
        <X v-if="open" class="size-5" /><Menu v-else class="size-5" />
      </button>
    </div>
    <nav v-if="open" aria-label="Site" class="border-t border-line bg-white px-4 py-3 md:hidden" @click="open = false">
      <a href="/#features" class="block py-2 text-ink">What it does</a>
      <a href="/#support" class="block py-2 text-ink">Support</a>
      <a href="/#questions" class="block py-2 text-ink">Questions</a>
      <div class="mt-2 flex gap-2">
        <RouterLink v-if="user" to="/app" class="flex h-10 flex-1 items-center justify-center rounded-lg bg-pine-600 text-sm font-semibold text-white">Open the portal</RouterLink>
        <template v-else>
          <RouterLink to="/signin" class="flex h-10 flex-1 items-center justify-center rounded-lg border border-line text-sm font-medium text-ink">Sign in</RouterLink>
          <RouterLink to="/signup" class="flex h-10 flex-1 items-center justify-center rounded-lg bg-pine-600 text-sm font-semibold text-white">Create account</RouterLink>
        </template>
      </div>
    </nav>
  </header>
</template>
