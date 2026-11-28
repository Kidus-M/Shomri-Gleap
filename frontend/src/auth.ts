// Sign-in state for the app. The session token lives in an httpOnly cookie set by
// the API, so scripts never touch it; we only ask the API who is signed in.

import { computed, reactive } from "vue";
import { notifyIdentityChanged } from "@/feedback-kit/identity";

export interface User {
  id: string;
  name: string;
  email: string;
  role: "staff" | "member";
  title?: string | null;
}

const state = reactive<{ user: User | null; loaded: boolean }>({ user: null, loaded: false });
let loading: Promise<void> | null = null;

async function request<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api/auth${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: "same-origin",
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof data.detail === "string" ? data.detail : Array.isArray(data.detail) ? friendly(data.detail[0]) : null;
    throw new Error(detail || "Something went wrong. Try again.");
  }
  return data as T;
}

function friendly(err: { loc?: string[]; type?: string } | undefined) {
  const field = err?.loc?.at(-1);
  if (field === "password") return "Use at least 8 characters for your password.";
  if (field === "name") return "Enter your name.";
  if (field === "email") return "Enter a valid email address.";
  return null;
}

/** Ask the API who is signed in. Safe to call many times. */
export function loadUser(force = false): Promise<void> {
  if (state.loaded && !force) return Promise.resolve();
  loading ??= request<User>("/me")
    .then((u) => (state.user = u))
    .catch(() => (state.user = null))
    .then(() => {
      state.loaded = true;
      loading = null;
    });
  return loading;
}

export async function signIn(email: string, password: string) {
  state.user = await request<User>("/signin", { email, password });
  notifyIdentityChanged();
}

export async function signUp(name: string, email: string, password: string) {
  state.user = await request<User>("/signup", { name, email, password });
  notifyIdentityChanged();
}

export async function signOut() {
  await request("/signout", {});
  state.user = null;
  notifyIdentityChanged();
}

export function useAuth() {
  return {
    user: computed(() => state.user),
    loaded: computed(() => state.loaded),
    isStaff: computed(() => state.user?.role === "staff"),
  };
}
