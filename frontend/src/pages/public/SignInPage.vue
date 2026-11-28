<script setup lang="ts">
import { ref } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { Eye, EyeOff } from "lucide-vue-next";
import AuthLayout from "@/components/AuthLayout.vue";
import { signIn } from "@/auth";

const route = useRoute();
const router = useRouter();
const email = ref("");
const password = ref("");
const show = ref(false);
const busy = ref(false);
const error = ref<string | null>(null);
const input = "h-11 w-full rounded-lg border border-line bg-white px-3.5 text-[15px] text-ink focus:border-pine-600 focus:outline-none focus:ring-3 focus:ring-pine-100";

function nextPath() {
  const next = String(route.query.next ?? "");
  return next.startsWith("/") && !next.startsWith("//") ? next : "/app";
}

async function submit() {
  busy.value = true;
  error.value = null;
  try {
    await signIn(email.value.trim(), password.value);
    router.replace(nextPath());
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Couldn't sign you in. Try again.";
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <AuthLayout title="Sign in" subtitle="Welcome back. Pick up where you left off.">
    <form class="space-y-4" novalidate @submit.prevent="submit">
      <label class="block text-sm">
        <span class="mb-1.5 block font-medium text-ink">Email</span>
        <input v-model="email" type="email" autocomplete="email" required :class="input" />
      </label>
      <label class="block text-sm">
        <span class="mb-1.5 block font-medium text-ink">Password</span>
        <span class="relative block">
          <input v-model="password" :type="show ? 'text' : 'password'" autocomplete="current-password" required :class="[input, 'pr-11']" />
          <button type="button" class="absolute right-1 top-1/2 grid size-9 -translate-y-1/2 place-items-center rounded-md text-muted hover:text-ink" :aria-label="show ? 'Hide password' : 'Show password'" @click="show = !show">
            <EyeOff v-if="show" class="size-4" /><Eye v-else class="size-4" />
          </button>
        </span>
      </label>
      <p v-if="error" role="alert" class="rounded-lg bg-[#fbe4e4] px-3 py-2 text-sm text-[#a12d2d]">{{ error }}</p>
      <button type="submit" :disabled="busy || !email || !password" class="h-11 w-full rounded-lg bg-pine-600 text-[15px] font-semibold text-white hover:bg-pine-700 disabled:opacity-50">
        {{ busy ? "Signing in…" : "Sign in" }}
      </button>
    </form>
    <p class="mt-6 text-sm text-ink-2">
      New to Shomri? <RouterLink :to="{ path: '/signup', query: route.query }" class="font-medium text-pine-700 hover:underline">Create an account</RouterLink>
    </p>
    <p class="mt-2 text-sm text-ink-2">Forgot your password? Use the help button to message our team.</p>
  </AuthLayout>
</template>
