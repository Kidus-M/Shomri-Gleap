<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { ArrowUpRight, Check, Circle, EyeOff, Highlighter, PenLine, Redo2, Square, Trash2, Type, Undo2, X } from "lucide-vue-next";
import { KIT_IGNORE_CLASS } from "../capture";

type Tool = "pen" | "marker" | "arrow" | "rect" | "ellipse" | "redact" | "text";
type Point = [number, number];
interface Shape {
  tool: Tool;
  color: string;
  points: Point[];
  text?: string;
}

const props = defineProps<{ image: string }>();
const emit = defineEmits<{ done: [dataUrl: string]; cancel: [] }>();

const TOOLS = [
  { id: "pen", label: "Draw", icon: PenLine },
  { id: "ellipse", label: "Circle", icon: Circle },
  { id: "rect", label: "Box", icon: Square },
  { id: "arrow", label: "Arrow", icon: ArrowUpRight },
  { id: "marker", label: "Highlight", icon: Highlighter },
  { id: "text", label: "Text", icon: Type },
  { id: "redact", label: "Hide private info", icon: EyeOff },
] as const;
const COLORS = ["#E5484D", "#F5A524", "#2F6FEB", "#12A150", "#111827"];

const canvas = ref<HTMLCanvasElement | null>(null);
const wrap = ref<HTMLDivElement | null>(null);
const textInput = ref<HTMLInputElement | null>(null);
const tool = ref<Tool>("ellipse");
const color = ref(COLORS[0]);
const shapes = ref<Shape[]>([]);
const redoStack = ref<Shape[]>([]);
const draft = ref<Shape | null>(null);
const textAt = ref<{ point: Point; left: number; top: number } | null>(null);
const textValue = ref("");
let img: HTMLImageElement | null = null;

const unit = () => (img ? Math.max(img.naturalWidth, img.naturalHeight) / 500 : 2);
const canUndo = computed(() => shapes.value.length > 0);

function drawShape(ctx: CanvasRenderingContext2D, s: Shape, u: number) {
  const a = s.points[0];
  const b = s.points[s.points.length - 1];
  ctx.save();
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.strokeStyle = s.color;
  ctx.fillStyle = s.color;
  ctx.lineWidth = u * 1.6;
  if (s.tool === "pen" || s.tool === "marker") {
    if (s.tool === "marker") {
      ctx.globalAlpha = 0.35;
      ctx.lineWidth = u * 7;
      ctx.lineCap = "square";
    }
    ctx.beginPath();
    s.points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.stroke();
  } else if (s.tool === "rect") {
    ctx.strokeRect(a[0], a[1], b[0] - a[0], b[1] - a[1]);
  } else if (s.tool === "ellipse") {
    ctx.beginPath();
    ctx.ellipse((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, Math.abs(b[0] - a[0]) / 2, Math.abs(b[1] - a[1]) / 2, 0, 0, Math.PI * 2);
    ctx.stroke();
  } else if (s.tool === "arrow") {
    const angle = Math.atan2(b[1] - a[1], b[0] - a[0]);
    const head = u * 7;
    ctx.beginPath();
    ctx.moveTo(a[0], a[1]);
    ctx.lineTo(b[0], b[1]);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(b[0], b[1]);
    ctx.lineTo(b[0] - head * Math.cos(angle - 0.45), b[1] - head * Math.sin(angle - 0.45));
    ctx.lineTo(b[0] - head * Math.cos(angle + 0.45), b[1] - head * Math.sin(angle + 0.45));
    ctx.closePath();
    ctx.fill();
  } else if (s.tool === "redact") {
    ctx.fillStyle = "#1f2430";
    ctx.fillRect(a[0], a[1], b[0] - a[0], b[1] - a[1]);
  } else if (s.tool === "text") {
    const size = u * 9;
    ctx.font = `600 ${size}px system-ui, sans-serif`;
    const w = ctx.measureText(s.text ?? "").width;
    ctx.fillStyle = "rgba(255,255,255,0.92)";
    ctx.fillRect(a[0] - u * 2, a[1] - size, w + u * 4, size * 1.35);
    ctx.fillStyle = s.color;
    ctx.fillText(s.text ?? "", a[0], a[1]);
  }
  ctx.restore();
}

function render(list: Shape[]) {
  const c = canvas.value;
  if (!c || !img) return;
  const ctx = c.getContext("2d")!;
  ctx.clearRect(0, 0, c.width, c.height);
  ctx.drawImage(img, 0, 0);
  for (const s of list) drawShape(ctx, s, unit());
}

watch([shapes, draft], () => render(draft.value ? [...shapes.value, draft.value] : shapes.value), { deep: true });

onMounted(() => {
  const image = new Image();
  image.onload = () => {
    img = image;
    canvas.value!.width = image.naturalWidth;
    canvas.value!.height = image.naturalHeight;
    render(shapes.value);
  };
  image.src = props.image;
  window.addEventListener("keydown", onKey);
});
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));

function onKey(e: KeyboardEvent) {
  if (textAt.value) return;
  if (e.key === "Escape") emit("cancel");
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
    e.preventDefault();
    if (e.shiftKey) redo();
    else undo();
  }
}

function toImagePoint(e: PointerEvent): Point {
  const c = canvas.value!;
  const rect = c.getBoundingClientRect();
  return [((e.clientX - rect.left) / rect.width) * c.width, ((e.clientY - rect.top) / rect.height) * c.height];
}

async function onDown(e: PointerEvent) {
  if (!img) return;
  const p = toImagePoint(e);
  if (tool.value === "text") {
    const box = wrap.value!.getBoundingClientRect();
    textAt.value = { point: p, left: e.clientX - box.left, top: e.clientY - box.top };
    textValue.value = "";
    await nextTick();
    textInput.value?.focus();
    return;
  }
  (e.target as Element).setPointerCapture(e.pointerId);
  draft.value = { tool: tool.value, color: color.value, points: [p, p] };
}

function onMove(e: PointerEvent) {
  const d = draft.value;
  if (!d) return;
  const p = toImagePoint(e);
  d.points = d.tool === "pen" || d.tool === "marker" ? [...d.points, p] : [d.points[0], p];
}

function onUp() {
  const d = draft.value;
  if (!d) return;
  const a = d.points[0];
  const b = d.points[d.points.length - 1];
  if (Math.hypot(b[0] - a[0], b[1] - a[1]) > 3 || d.points.length > 3) {
    shapes.value.push(d);
    redoStack.value = [];
  }
  draft.value = null;
}

function commitText() {
  if (textAt.value && textValue.value.trim()) {
    shapes.value.push({ tool: "text", color: color.value, points: [textAt.value.point], text: textValue.value.trim() });
    redoStack.value = [];
  }
  textAt.value = null;
}

function undo() {
  const s = shapes.value.pop();
  if (s) redoStack.value.push(s);
}
function redo() {
  const s = redoStack.value.pop();
  if (s) shapes.value.push(s);
}
function clearAll() {
  shapes.value = [];
  redoStack.value = [];
}
function finish() {
  render(shapes.value);
  emit("done", canvas.value!.toDataURL("image/png"));
}
</script>

<template>
  <div :class="['fk-editor', KIT_IGNORE_CLASS]" role="dialog" aria-modal="true" aria-label="Mark the problem on your screenshot">
    <div class="fk-editor-bar">
      <div class="fk-editor-hint">Circle or draw on the part that looks wrong.</div>
      <div class="fk-toolgroup" role="toolbar" aria-label="Drawing tools">
        <button
          v-for="t in TOOLS"
          :key="t.id"
          type="button"
          class="fk-tool"
          :aria-pressed="tool === t.id"
          :title="t.label"
          :aria-label="t.label"
          @click="tool = t.id"
        >
          <component :is="t.icon" :size="18" />
        </button>
      </div>
      <div class="fk-toolgroup" role="radiogroup" aria-label="Colour">
        <button
          v-for="c in COLORS"
          :key="c"
          type="button"
          role="radio"
          :aria-checked="color === c"
          :aria-label="`Colour ${c}`"
          class="fk-swatch"
          :style="{ background: c }"
          @click="color = c"
        />
      </div>
      <div class="fk-toolgroup">
        <button type="button" class="fk-tool" title="Undo (Ctrl+Z)" aria-label="Undo" :disabled="!canUndo" @click="undo"><Undo2 :size="18" /></button>
        <button type="button" class="fk-tool" title="Redo" aria-label="Redo" :disabled="!redoStack.length" @click="redo"><Redo2 :size="18" /></button>
        <button type="button" class="fk-tool" title="Clear all marks" aria-label="Clear all marks" :disabled="!canUndo" @click="clearAll"><Trash2 :size="18" /></button>
      </div>
      <div class="fk-editor-actions">
        <button type="button" class="fk-btn fk-btn-ghost fk-btn-dark" @click="emit('cancel')"><X :size="16" /> Discard</button>
        <button type="button" class="fk-btn fk-btn-primary" @click="finish"><Check :size="16" /> Attach screenshot</button>
      </div>
    </div>
    <div class="fk-editor-stage">
      <div ref="wrap" class="fk-canvas-wrap">
        <canvas
          ref="canvas"
          class="fk-canvas"
          :data-tool="tool"
          @pointerdown="onDown"
          @pointermove="onMove"
          @pointerup="onUp"
          @pointercancel="onUp"
        />
        <input
          v-if="textAt"
          ref="textInput"
          v-model="textValue"
          class="fk-text-input"
          :style="{ left: `${textAt.left}px`, top: `${textAt.top}px`, color }"
          placeholder="Type a note, then Enter"
          @blur="commitText"
          @keydown.enter="commitText"
          @keydown.esc="textAt = null"
        />
      </div>
    </div>
  </div>
</template>
