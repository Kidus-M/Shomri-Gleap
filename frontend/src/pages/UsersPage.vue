<script setup lang="ts">
import { ref } from "vue";
import { UserPlus } from "lucide-vue-next";
import AppPanel from "@/components/AppPanel.vue";
import PageHeader from "@/components/PageHeader.vue";
import { USERS } from "@/components/demo-data";
import { btn } from "@/components/ui";
import Avatar from "@/feedback-kit/hub/Avatar.vue";

const users = ref([...USERS]);
const inviting = ref(false);
const email = ref("");
const role = ref("Viewer");
function invite() {
  if (!email.value.includes("@")) return;
  users.value.push({ name: email.value.split("@")[0], email: email.value, role: role.value, lastSeen: "Invited" });
  email.value = "";
  inviting.value = false;
}
</script>

<template>
  <PageHeader title="Users" description="People who can sign in to Shomri Admin and what they can change.">
    <template #actions><button type="button" :class="btn.primary" @click="inviting = !inviting"><UserPlus class="size-4" /> Invite user</button></template>
  </PageHeader>
  <AppPanel v-if="inviting" class="mb-4">
    <form class="flex flex-wrap items-end gap-3 p-4" @submit.prevent="invite">
      <label class="min-w-60 flex-1 text-sm">
        <span class="mb-1 block font-medium text-ink">Email</span>
        <input v-model="email" type="email" required placeholder="name@company.com" class="h-9 w-full rounded-lg border border-line px-3 focus:border-pine-600 focus:outline-none" />
      </label>
      <label class="text-sm">
        <span class="mb-1 block font-medium text-ink">Role</span>
        <select v-model="role" class="h-9 rounded-lg border border-line bg-white px-2"><option>Viewer</option><option>Editor</option><option>Admin</option></select>
      </label>
      <button type="submit" :class="btn.primary">Send invite</button>
    </form>
  </AppPanel>
  <AppPanel :title="`${users.length} people`">
    <ul class="divide-y divide-line">
      <li v-for="u in users" :key="u.email" class="flex items-center gap-3 px-4 py-3 text-sm">
        <Avatar :name="u.name" :size="32" />
        <span class="min-w-0 flex-1">
          <span class="block truncate font-medium text-ink">{{ u.name }}</span>
          <span class="block truncate text-[12.5px] text-muted">{{ u.email }}</span>
        </span>
        <span class="hidden w-28 text-ink-2 sm:block">{{ u.lastSeen }}</span>
        <span class="w-16 rounded-md bg-canvas px-2 py-0.5 text-center text-[12px] font-medium text-ink-2">{{ u.role }}</span>
      </li>
    </ul>
  </AppPanel>
</template>
