<script setup lang="ts">
import { BadgeCheck, UserRound } from "lucide-vue-next";
import type { Reporter } from "../types";

// Shows whether a report came from a signed-in user (identity from their token)
// or a visitor who wasn't signed in (details unverified).
withDefaults(defineProps<{ reporter: Partial<Reporter>; compact?: boolean }>(), { compact: false });
</script>

<template>
  <span
    v-if="reporter.kind === 'visitor'"
    class="inline-flex shrink-0 items-center gap-1 rounded-md bg-[#fbf1dc] px-1.5 py-0.5 text-[11.5px] font-semibold text-[#87590a]"
    :title="reporter.email ? `Not signed in. Left the email ${reporter.email}, which isn't verified.` : 'Not signed in and left no email.'"
  >
    <UserRound class="size-3" />{{ compact ? "Visitor" : reporter.email ? "Visitor · email unverified" : "Visitor · no email" }}
  </span>
  <span
    v-else
    class="inline-flex shrink-0 items-center gap-1 rounded-md bg-pine-50 px-1.5 py-0.5 text-[11.5px] font-semibold text-pine-700"
    title="Signed in. Identity comes from their session token."
  >
    <BadgeCheck class="size-3" />{{ compact ? "Signed in" : reporter.role === "staff" ? "Signed in · staff" : "Signed in" }}
  </span>
</template>
