<script setup lang="ts">
import PageHeader from "@/components/PageHeader.vue";
import { useTeam } from "@/components/useTeam";
import SupportInbox from "@/feedback-kit/hub/SupportInbox.vue";

const { actor, team } = useTeam();
</script>

<template>
  <PageHeader title="Support inbox" description="Messages from the widget. The AI assistant answers first; once you reply, it steps back." />
  <SupportInbox :actor="actor" :team="team" bugs-path="/app/feedback/bugs" />
</template>
