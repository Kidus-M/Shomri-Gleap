// Identity helpers for the widget.
//
// Signed-in users are recognised by the server from their session token (cookie
// or Bearer header), so the widget never sends who it thinks the user is.
// People who aren't signed in get a random visitor id kept in this browser.

export const IDENTITY_EVENT = "feedback-kit:identity-changed";
const KEY = "fk-visitor-id";
let memoryId: string | null = null;

function randomId() {
  const bytes = new Uint8Array(12);
  crypto.getRandomValues(bytes);
  return `visitor-${Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("")}`;
}

export function getVisitorId(): string {
  try {
    let id = localStorage.getItem(KEY);
    if (!id || !/^visitor-[a-z0-9]{12,40}$/.test(id)) {
      id = randomId();
      localStorage.setItem(KEY, id);
    }
    return id;
  } catch {
    // Storage blocked (private mode): keep one id for this page view.
    memoryId ??= randomId();
    return memoryId;
  }
}

/** Call after your app signs someone in or out so the widget reloads who it's talking to. */
export function notifyIdentityChanged() {
  window.dispatchEvent(new CustomEvent(IDENTITY_EVENT));
}
