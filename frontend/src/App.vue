<script setup lang="ts">
import { computed } from "vue";
import { RouterView } from "vue-router";
import FeedbackWidget from "@/feedback-kit/widget/FeedbackWidget.vue";
import { useAuth } from "./auth";

// The widget is on every page: the public site, sign-in pages and the portal.
// Who is reporting is worked out by the API from the session cookie.
const { user } = useAuth();
const context = computed(() => ({
  appVersion: "2.14.0",
  area: user.value ? "portal" : "public site",
  ...(user.value ? { role: user.value.title ?? user.value.role } : {}),
}));
</script>

<template>
  <RouterView />
  <FeedbackWidget team-name="Shomri support" :custom-data="context" />
</template>
