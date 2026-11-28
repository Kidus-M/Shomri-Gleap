import { KIT_IGNORE_CLASS } from "./capture";

/** Render the visible part of the page to a PNG data URL, leaving the widget out. */
export async function capturePage(): Promise<string> {
  const { domToPng } = await import("modern-screenshot");
  const root = document.documentElement;
  const width = window.innerWidth;
  const height = window.innerHeight;
  return domToPng(root, {
    width,
    height,
    scale: Math.min(window.devicePixelRatio || 1, 2),
    backgroundColor: getComputedStyle(document.body).backgroundColor || "#ffffff",
    style: { transform: `translate(${-window.scrollX}px, ${-window.scrollY}px)` },
    filter: (node) => !(node instanceof Element && node.classList.contains(KIT_IGNORE_CLASS)),
  });
}

/** Read a PNG from the clipboard (after Print Screen). Returns null when not allowed or empty. */
export async function readClipboardImage(): Promise<string | null> {
  try {
    if (!navigator.clipboard?.read) return null;
    const items = await navigator.clipboard.read();
    for (const item of items) {
      const type = item.types.find((t) => t.startsWith("image/"));
      if (type) return blobToDataUrl(await item.getType(type));
    }
  } catch {
    // Permission denied or document not focused.
  }
  return null;
}

export function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}
