import { useMutation } from "@tanstack/react-query";
import { type PointerEvent, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, Dialog, Notice } from "@/shared/ui";

import { savePhoto } from "../api";
import { type Crop, cutSquare, dragFocus, frameStyle } from "../avatarCrop";

/** The width of the round frame, in pixels. */
const FRAME = 280;

/** Props of {@link CropDialog}. */
export interface CropDialogProps {
  /** The chosen picture, already loaded. */
  photo: HTMLImageElement;
  onClose: () => void;
  onSaved: () => void;
}

/** Drags and zooms a photo inside a round frame, cuts that square out and saves it as the profile photo. */
export function CropDialog({ photo, onClose, onSaved }: CropDialogProps) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const [crop, setCrop] = useState<Crop>({ zoom: 1, fx: 50, fy: 50 });
  const drag = useRef<{ x: number; y: number; crop: Crop } | null>(null);
  const save = useMutation({ mutationFn: async () => savePhoto(await cutSquare(photo, crop)), onSuccess: onSaved });

  const start = (event: PointerEvent<HTMLDivElement>) => {
    drag.current = { x: event.clientX, y: event.clientY, crop };
    event.currentTarget.setPointerCapture(event.pointerId);
    event.preventDefault();
  };
  const move = (event: PointerEvent<HTMLDivElement>) => {
    const from = drag.current;
    if (!from) return;
    const [dx, dy] = [event.clientX - from.x, event.clientY - from.y];
    setCrop(dragFocus(photo.naturalWidth, photo.naturalHeight, from.crop, FRAME, dx, dy));
  };
  const stop = () => {
    drag.current = null;
  };

  return (
    <Dialog
      open
      holdsInput
      onClose={onClose}
      title={t("profile.crop")}
      description={t("profile.crop.hint")}
      data-testid="crop"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {t("ui.cancel")}
          </Button>
          <Button
            loading={save.isPending}
            data-testid="crop-save"
            onClick={() => {
              save.mutate();
            }}
          >
            {t("profile.photo.save")}
          </Button>
        </>
      }
    >
      <div className="flex flex-col items-center gap-4">
        <div
          data-testid="crop-frame"
          className="relative cursor-grab touch-none overflow-hidden rounded-full bg-sunken select-none active:cursor-grabbing"
          style={{ width: FRAME, height: FRAME }}
          onPointerDown={start}
          onPointerMove={move}
          onPointerUp={stop}
          onPointerCancel={stop}
        >
          <img
            src={photo.src}
            alt=""
            draggable={false}
            className="absolute max-w-none"
            style={frameStyle(photo.naturalWidth, photo.naturalHeight, crop, FRAME)}
          />
        </div>
        <label className="flex min-h-touch w-full max-w-xs items-center gap-3 font-medium">
          {t("editor.photo.zoom")}
          <input
            type="range"
            min="1"
            max="3"
            step="0.02"
            value={crop.zoom}
            data-testid="crop-zoom"
            className="min-w-0 flex-1 cursor-pointer accent-outline"
            onChange={(event) => {
              setCrop({ ...crop, zoom: Number(event.target.value) });
            }}
          />
        </label>
        <Notice tone="error" data-testid="crop-error">
          {errorText(save.error)}
        </Notice>
      </div>
    </Dialog>
  );
}
