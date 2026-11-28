declare module "rrweb-player" {
  interface PlayerOptions {
    target: HTMLElement;
    props: Record<string, unknown> & { events: unknown[] };
  }
  export default class RrwebPlayer {
    constructor(options: PlayerOptions);
    goto(timeOffset: number, play?: boolean): void;
    $destroy(): void;
  }
}

declare module "rrweb-player/dist/style.css";
