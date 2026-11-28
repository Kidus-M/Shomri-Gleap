<script setup lang="ts">
import PageHeader from "@/components/PageHeader.vue";
import IdeasBoard from "@/feedback-kit/hub/IdeasBoard.vue";
</script>

<template>
  <PageHeader title="Ideas" description="Suggestions from people using the portal, ranked by votes. Set a status so voters see what's planned." />
  <IdeasBoard />
</template>
