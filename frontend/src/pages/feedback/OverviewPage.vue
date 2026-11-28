<script setup lang="ts">
import PageHeader from "@/components/PageHeader.vue";
import HubOverview from "@/feedback-kit/hub/HubOverview.vue";

const PATHS = { bugs: "/app/feedback/bugs", ideas: "/app/feedback/ideas", inbox: "/app/feedback/inbox", help: "/app/feedback/help" };
</script>

<template>
  <PageHeader title="Feedback overview" description="How bugs, ideas and support are going across the team." />
  <HubOverview :paths="PATHS" />
</template>
