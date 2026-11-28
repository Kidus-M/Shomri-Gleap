<script setup lang="ts">
import { computed, ref } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { Eye, EyeOff } from "lucide-vue-next";
import AuthLayout from "@/components/AuthLayout.vue";
import { signUp } from "@/auth";

const route = useRoute();
const router = useRouter();
const name = ref("");
const email = ref("");
const password = ref("");
const show = ref(false);
const busy = ref(false);
const error = ref<string | null>(null);
const input = "h-11 w-full rounded-lg border border-line bg-white px-3.5 text-[15px] text-ink focus:border-pine-600 focus:outline-none focus:ring-3 focus:ring-pine-100";
const passwordHint = computed(() => (password.value && password.value.length < 8 ? `${8 - password.value.length} more characters` : "At least 8 characters"));

async function submit() {
  if (password.value.length < 8) {
    error.value = "Use at least 8 characters for your password.";
    return;
  }
  busy.value = true;
  error.value = null;
  try {
    await signUp(name.value.trim(), email.value.trim(), password.value);
    const next = String(route.query.next ?? "");
    router.replace(next.startsWith("/") && !next.startsWith("//") ? next : "/app");
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Couldn't create your account. Try again.";
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <AuthLayout title="Create your account" subtitle="Free to start. Anything you reported before signing up moves to your account.">
    <form class="space-y-4" novalidate @submit.prevent="submit">
      <label class="block text-sm">
        <span class="mb-1.5 block font-medium text-ink">Full name</span>
        <input v-model="name" autocomplete="name" required :class="input" />
      </label>
      <label class="block text-sm">
        <span class="mb-1.5 block font-medium text-ink">Work email</span>
        <input v-model="email" type="email" autocomplete="email" required :class="input" />
      </label>
      <label class="block text-sm">
        <span class="mb-1.5 block font-medium text-ink">Password</span>
        <span class="relative block">
          <input v-model="password" :type="show ? 'text' : 'password'" autocomplete="new-password" required minlength="8" :class="[input, 'pr-11']" aria-describedby="pw-hint" />
          <button type="button" class="absolute right-1 top-1/2 grid size-9 -translate-y-1/2 place-items-center rounded-md text-muted hover:text-ink" :aria-label="show ? 'Hide password' : 'Show password'" @click="show = !show">
            <EyeOff v-if="show" class="size-4" /><Eye v-else class="size-4" />
          </button>
        </span>
        <span id="pw-hint" class="mt-1 block text-[12.5px] text-muted">{{ passwordHint }}</span>
      </label>
      <p v-if="error" role="alert" class="rounded-lg bg-[#fbe4e4] px-3 py-2 text-sm text-[#a12d2d]">{{ error }}</p>
      <button type="submit" :disabled="busy || !name || !email || !password" class="h-11 w-full rounded-lg bg-pine-600 text-[15px] font-semibold text-white hover:bg-pine-700 disabled:opacity-50">
        {{ busy ? "Creating your account…" : "Create account" }}
      </button>
    </form>
    <p class="mt-6 text-sm text-ink-2">
      Already have an account? <RouterLink :to="{ path: '/signin', query: route.query }" class="font-medium text-pine-700 hover:underline">Sign in</RouterLink>
    </p>
  </AuthLayout>
</template>
