<script setup lang="ts">
import { useTeam } from "@/components/useTeam";
import BugDetail from "@/feedback-kit/hub/BugDetail.vue";

defineProps<{ id: string }>();
const { actor, team } = useTeam();
</script>

<template>
  <BugDetail :id="id" base-path="/app/feedback/bugs" :actor="actor" :team="team" />
</template>
