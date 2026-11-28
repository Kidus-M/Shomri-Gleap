<script setup lang="ts">
import { ref } from "vue";
import AppPanel from "@/components/AppPanel.vue";
import PageHeader from "@/components/PageHeader.vue";
import { btn } from "@/components/ui";
import { useAuth } from "@/auth";

const { user } = useAuth();

const input = "h-9 w-full rounded-lg border border-line bg-white px-3 text-sm focus:border-pine-600 focus:outline-none focus:ring-3 focus:ring-pine-100";
const NOTIFY = ["New bug reports", "Support messages waiting more than 1 hour", "Weekly revenue summary"];
const saved = ref(false);
function save() {
  saved.value = true;
  setTimeout(() => (saved.value = false), 2500);
}
</script>

<template>
  <PageHeader title="Settings" description="Your profile, notifications and region." />
  <form class="grid max-w-3xl gap-5" @submit.prevent="save">
    <AppPanel title="Profile">
      <div class="grid gap-4 p-4 sm:grid-cols-2">
        <label class="text-sm"><span class="mb-1 block font-medium">Full name</span><input name="name" :value="user?.name" :class="input" /></label>
        <label class="text-sm"><span class="mb-1 block font-medium">Email</span><input name="email" type="email" :value="user?.email" :class="input" readonly /></label>
        <label class="text-sm sm:col-span-2"><span class="mb-1 block font-medium">New password</span><input name="password" type="password" autocomplete="new-password" placeholder="Leave empty to keep your current password" :class="input" /></label>
      </div>
    </AppPanel>
    <AppPanel title="Notifications">
      <div class="space-y-3 p-4 text-sm">
        <label v-for="(l, i) in NOTIFY" :key="l" class="flex items-center gap-2.5">
          <input type="checkbox" :checked="i < 2" class="size-4 accent-pine-600" /> {{ l }}
        </label>
      </div>
    </AppPanel>
    <AppPanel title="Region">
      <div class="grid gap-4 p-4 sm:grid-cols-2">
        <label class="text-sm"><span class="mb-1 block font-medium">Language</span><select :class="input"><option>English (UK)</option><option>English (US)</option><option>Amharic</option></select></label>
        <label class="text-sm"><span class="mb-1 block font-medium">Time zone</span><select :class="input"><option>East Africa Time (UTC+3)</option></select></label>
      </div>
    </AppPanel>
    <div class="flex items-center gap-3">
      <button type="submit" :class="btn.primary">Save changes</button>
      <span v-if="saved" role="status" class="text-sm text-pine-700">Changes saved</span>
    </div>
  </form>
</template>
