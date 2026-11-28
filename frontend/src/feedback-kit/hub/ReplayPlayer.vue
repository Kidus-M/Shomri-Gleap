<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import "rrweb-player/dist/style.css";

import type { ReplayHandle } from "./ui";

const props = defineProps<{ events: { timestamp: number }[] }>();
const emit = defineEmits<{ ready: [handle: ReplayHandle] }>();
const host = ref<HTMLDivElement | null>(null);
const failed = ref(false);
let player: { goto: (t: number, play?: boolean) => void; $destroy?: () => void } | null = null;

onMounted(async () => {
  try {
    const { default: RrwebPlayer } = await import("rrweb-player");
    if (!host.value) return;
    const width = host.value.clientWidth;
    player = new RrwebPlayer({
      target: host.value,
      props: { events: props.events, width, height: Math.max(Math.round(width * 0.56), 240), autoPlay: false, showController: true, skipInactive: true, mouseTail: { strokeStyle: "#d64545" } },
    });
    const start = props.events[0]?.timestamp ?? 0;
    const end = props.events[props.events.length - 1]?.timestamp ?? start;
    emit("ready", { seekTo: (ts) => player?.goto(Math.max(0, Math.min(ts - start, end - start)), false) });
  } catch (err) {
    console.warn("[feedback-kit] replay failed", err);
    failed.value = true;
  }
});
onBeforeUnmount(() => player?.$destroy?.());
</script>

<template>
  <p v-if="failed" class="p-6 text-sm text-muted">This replay couldn't be played in this browser.</p>
  <div v-else ref="host" class="fk-replay w-full overflow-hidden rounded-lg" />
</template>
