/** The pause after a change before the server is asked for a new picture. */
export const PREVIEW_DELAY = 300;

/** What {@link createPreviewer} needs from the editor. */
export interface PreviewerOptions<Change> {
  /** The state to draw, read when it is sent, so it is always the newest; null when there is nothing to draw. */
  read: () => Change | null;
  /** Asks the server for the picture. */
  draw: (change: Change) => Promise<Blob>;
  /** Shows a picture; the address works until the next one is shown or the previews are dropped. */
  show: (url: string, change: Change) => void;
  /** The picture could not be drawn; the last one no longer shows the ad as it is. */
  fail: (error: unknown) => void;
}

/** Keeps the picture of the ad up to date while it is edited. */
export interface Previewer {
  /** Something changed: draw it after the pause, which starts again with every change. */
  ask: () => void;
  /** Forget the picture and whatever is on its way: the editor shows something else now. */
  drop: () => void;
}

/**
 * Asks for a preview after each pause in the changes. One picture at a time is drawn: the server draws them in turn
 * anyway, so a queue would only make the newest one late. Changes made meanwhile are sent when the answer is there.
 */
export function createPreviewer<Change>({ read, draw, show, fail }: PreviewerOptions<Change>): Previewer {
  let timer: ReturnType<typeof setTimeout> | undefined;
  let drawing = false;
  let again = false;
  let round = 0; // an answer from an earlier round is about something the editor no longer shows
  let shown: string | null = null; // the state in the last picture
  let url: string | null = null;

  const release = () => {
    if (url) URL.revokeObjectURL(url);
    url = null;
    shown = null;
  };

  async function send(): Promise<void> {
    if (drawing) {
      again = true;
      return;
    }
    const change = read();
    const state = JSON.stringify(change);
    if (!change || state === shown) return;
    const mine = round;
    drawing = true;
    try {
      const picture = await draw(change);
      if (mine === round) {
        release();
        url = URL.createObjectURL(picture);
        shown = state;
        show(url, change);
      }
    } catch (error) {
      if (mine === round) {
        release();
        fail(error);
      }
    } finally {
      drawing = false;
    }
    if (again) {
      again = false;
      await send();
    }
  }

  return {
    ask: () => {
      clearTimeout(timer);
      timer = setTimeout(() => void send(), PREVIEW_DELAY);
    },
    drop: () => {
      clearTimeout(timer);
      again = false;
      round += 1;
      release();
    },
  };
}
