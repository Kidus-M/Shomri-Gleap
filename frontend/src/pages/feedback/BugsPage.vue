<script setup lang="ts">
import PageHeader from "@/components/PageHeader.vue";
import { useTeam } from "@/components/useTeam";
import BugBoard from "@/feedback-kit/hub/BugBoard.vue";

const { actor, team } = useTeam();
</script>

<template>
  <PageHeader title="Bugs" description="Reports from signed-in users and visitors, with screenshots, replays and logs. Drag a card to change its status." />
  <BugBoard base-path="/app/feedback/bugs" :actor="actor" :team="team" />
</template>
