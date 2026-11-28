import { computed, ref } from "vue";
import { useAuth } from "@/auth";
import { createFeedbackClient } from "@/feedback-kit/api";

const team = ref<string[]>([]);
let loaded = false;

/** The signed-in staff member and the people bugs and chats can be assigned to. */
export function useTeam() {
  const { user } = useAuth();
  if (!loaded) {
    loaded = true;
    createFeedbackClient().team().then((t) => (team.value = t)).catch(() => (loaded = false));
  }
  return {
    actor: computed(() => user.value?.name ?? "Team"),
    team: computed(() => (team.value.length ? team.value : user.value ? [user.value.name] : [])),
  };
}
