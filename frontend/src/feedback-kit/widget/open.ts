export type OpenView = "home" | "help" | "bug" | "idea" | "support" | "reports" | "news";

export const OPEN_EVENT = "feedback-kit:open";

/** Open the widget from anywhere in the host app, e.g. a "Report a problem" menu item. */
export function openFeedback(view: OpenView = "home") {
  window.dispatchEvent(new CustomEvent(OPEN_EVENT, { detail: { view } }));
}
