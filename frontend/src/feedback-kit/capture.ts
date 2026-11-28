// Captures what Gleap-style bug reports carry: console logs, network requests,
// JavaScript errors, user steps (breadcrumbs), environment info and a rolling
// rrweb session recording of the last ~60 seconds.

import type {
  Breadcrumb,
  ConsoleEntry,
  EnvironmentInfo,
  NetworkEntry,
} from "./types";

const MAX_CONSOLE = 150;
const MAX_NETWORK = 80;
const MAX_CRUMBS = 40;
const CHECKOUT_MS = 30_000; // rrweb full snapshot every 30s; we keep 2 segments

/** Elements with this class are never recorded or screenshotted. */
export const KIT_IGNORE_CLASS = "fk-ignore";

interface CaptureState {
  installed: boolean;
  apiBase: string;
  console: ConsoleEntry[];
  network: NetworkEntry[];
  crumbs: Breadcrumb[];
  segments: unknown[][];
  stopRecording?: () => void;
}

const state: CaptureState = {
  installed: false,
  apiBase: "/api/feedback",
  console: [],
  network: [],
  crumbs: [],
  segments: [[]],
};

function push<T>(list: T[], item: T, max: number) {
  list.push(item);
  if (list.length > max) list.splice(0, list.length - max);
}

function stringify(value: unknown): string {
  if (typeof value === "string") return value;
  if (value instanceof Error) return `${value.name}: ${value.message}${value.stack ? "\n" + value.stack : ""}`;
  try {
    const seen = new WeakSet();
    return JSON.stringify(value, (_k, v) => {
      if (typeof v === "object" && v !== null) {
        if (seen.has(v)) return "[circular]";
        seen.add(v);
      }
      return v;
    });
  } catch {
    return String(value);
  }
}

function describeElement(el: Element | null): string {
  if (!el) return "unknown element";
  const target = el.closest("button, a, [role='button'], input, select, textarea, label, [data-fk-label]") ?? el;
  const custom = target.getAttribute("data-fk-label");
  if (custom) return custom;
  const text = (target.getAttribute("aria-label") || target.textContent || "").trim().replace(/\s+/g, " ").slice(0, 60);
  const tag = target.tagName.toLowerCase();
  if (text) return `${tag} "${text}"`;
  const id = target.id ? `#${target.id}` : "";
  return `${tag}${id}`;
}

function isKitRequest(url: string) {
  try {
    const u = new URL(url, window.location.href);
    return u.origin === window.location.origin && u.pathname.startsWith(state.apiBase);
  } catch {
    return false;
  }
}

function patchConsole() {
  const levels: ConsoleEntry["level"][] = ["log", "info", "warn", "error", "debug"];
  for (const level of levels) {
    const original = console[level].bind(console);
    console[level] = (...args: unknown[]) => {
      push(state.console, { level, message: args.map(stringify).join(" ").slice(0, 4000), at: Date.now() }, MAX_CONSOLE);
      original(...args);
    };
  }
}

function patchErrors() {
  window.addEventListener("error", (e) => {
    const message = e.error ? stringify(e.error) : `${e.message} (${e.filename}:${e.lineno})`;
    push(state.console, { level: "error", message: `Uncaught ${message}`, at: Date.now() }, MAX_CONSOLE);
    push(state.crumbs, { kind: "error", label: e.message || "Uncaught error", at: Date.now() }, MAX_CRUMBS);
  });
  window.addEventListener("unhandledrejection", (e) => {
    push(state.console, { level: "error", message: `Unhandled promise rejection: ${stringify(e.reason)}`, at: Date.now() }, MAX_CONSOLE);
    push(state.crumbs, { kind: "error", label: "Unhandled promise rejection", at: Date.now() }, MAX_CRUMBS);
  });
}

function patchFetch() {
  const original = window.fetch.bind(window);
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    const method = (init?.method || (input instanceof Request ? input.method : "GET")).toUpperCase();
    const started = performance.now();
    const at = Date.now();
    try {
      const res = await original(input, init);
      if (!isKitRequest(url)) {
        push(state.network, { method, url, status: res.status, durationMs: Math.round(performance.now() - started), at }, MAX_NETWORK);
      }
      return res;
    } catch (err) {
      if (!isKitRequest(url)) {
        push(state.network, { method, url, status: 0, durationMs: Math.round(performance.now() - started), at, error: stringify(err) }, MAX_NETWORK);
      }
      throw err;
    }
  };
}

function patchXhr() {
  const open = XMLHttpRequest.prototype.open;
  const send = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.open = function (this: XMLHttpRequest & { __fk?: { method: string; url: string } }, method: string, url: string | URL, ...rest: unknown[]) {
    this.__fk = { method: method.toUpperCase(), url: String(url) };
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    return (open as any).call(this, method, url, ...rest);
  } as typeof XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.send = function (this: XMLHttpRequest & { __fk?: { method: string; url: string } }, body?: Document | XMLHttpRequestBodyInit | null) {
    const meta = this.__fk;
    const started = performance.now();
    const at = Date.now();
    if (meta && !isKitRequest(meta.url)) {
      this.addEventListener("loadend", () => {
        push(state.network, { method: meta.method, url: meta.url, status: this.status, durationMs: Math.round(performance.now() - started), at }, MAX_NETWORK);
      });
    }
    return send.call(this, body);
  };
}

function trackBreadcrumbs() {
  document.addEventListener(
    "click",
    (e) => {
      const el = e.target as Element | null;
      if (!el || el.closest(`.${KIT_IGNORE_CLASS}`)) return;
      push(state.crumbs, { kind: "click", label: `Clicked ${describeElement(el)}`, at: Date.now() }, MAX_CRUMBS);
    },
    true,
  );
  document.addEventListener(
    "change",
    (e) => {
      const el = e.target as HTMLInputElement | null;
      if (!el || el.closest(`.${KIT_IGNORE_CLASS}`)) return;
      const name = el.name || el.id || el.getAttribute("aria-label") || el.tagName.toLowerCase();
      push(state.crumbs, { kind: "input", label: `Changed ${name}`, at: Date.now() }, MAX_CRUMBS);
    },
    true,
  );
  const logNav = () => push(state.crumbs, { kind: "navigation", label: `Opened ${window.location.pathname}`, at: Date.now() }, MAX_CRUMBS);
  for (const method of ["pushState", "replaceState"] as const) {
    const original = history[method].bind(history);
    history[method] = (...args: Parameters<History["pushState"]>) => {
      const before = window.location.pathname;
      const result = original(...args);
      if (window.location.pathname !== before) logNav();
      return result;
    };
  }
  window.addEventListener("popstate", logNav);
  logNav();
}

async function startRecording() {
  const { record } = await import("rrweb");
  const stop = record({
    emit(event, isCheckout) {
      if (isCheckout) {
        state.segments.push([]);
        if (state.segments.length > 2) state.segments.shift();
      }
      state.segments[state.segments.length - 1].push(event);
    },
    checkoutEveryNms: CHECKOUT_MS,
    blockClass: KIT_IGNORE_CLASS,
    maskAllInputs: false,
    maskInputOptions: { password: true },
    sampling: { mousemove: 50, scroll: 150, input: "last" },
  });
  state.stopRecording = stop ?? undefined;
}

/** Install all capture hooks once per page. Safe to call repeatedly. */
export function installCapture(options: { apiBase: string; recordSession: boolean }) {
  if (typeof window === "undefined" || state.installed) return;
  state.installed = true;
  state.apiBase = options.apiBase;
  patchConsole();
  patchErrors();
  patchFetch();
  patchXhr();
  trackBreadcrumbs();
  if (options.recordSession) {
    startRecording().catch((err) => console.warn("[feedback-kit] session recording unavailable", err));
  }
}

function detectBrowser(ua: string) {
  const checks: [RegExp, string][] = [
    [/Edg\/([\d.]+)/, "Edge"],
    [/OPR\/([\d.]+)/, "Opera"],
    [/Firefox\/([\d.]+)/, "Firefox"],
    [/Chrome\/([\d.]+)/, "Chrome"],
    [/Version\/([\d.]+).*Safari/, "Safari"],
  ];
  for (const [re, name] of checks) {
    const m = ua.match(re);
    if (m) return `${name} ${m[1].split(".")[0]}`;
  }
  return "Unknown browser";
}

function detectOs(ua: string) {
  if (/Windows NT 10/.test(ua)) return "Windows 10/11";
  if (/Windows/.test(ua)) return "Windows";
  if (/Android ([\d.]+)/.test(ua)) return `Android ${ua.match(/Android ([\d.]+)/)![1]}`;
  if (/iPhone|iPad/.test(ua)) return "iOS";
  if (/Mac OS X/.test(ua)) return "macOS";
  if (/Linux/.test(ua)) return "Linux";
  return "Unknown OS";
}

export function getEnvironment(): EnvironmentInfo {
  const ua = navigator.userAgent;
  return {
    url: window.location.href,
    pageTitle: document.title,
    userAgent: ua,
    browser: detectBrowser(ua),
    os: detectOs(ua),
    viewport: `${window.innerWidth} × ${window.innerHeight}`,
    screen: `${window.screen.width} × ${window.screen.height} @${window.devicePixelRatio}x`,
    language: navigator.language,
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    referrer: document.referrer,
  };
}

/** Snapshot of everything captured so far, for attaching to a report. */
export function getCaptureSnapshot() {
  return {
    consoleLogs: [...state.console],
    networkLogs: [...state.network],
    breadcrumbs: [...state.crumbs],
    replayEvents: state.segments.flat(),
    environment: getEnvironment(),
  };
}
