import { useMutation } from "@tanstack/react-query";
import { Camera } from "lucide-react";
import { type ChangeEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import type { User } from "@/features/auth";
import { API_BASE } from "@/shared/api/client";
import { useErrorText } from "@/shared/lib/useErrorText";
import { Button, useToast } from "@/shared/ui";

import { removePhoto } from "../api";
import { CropDialog } from "./CropDialog";

/** The picture in a file, ready to be drawn. The caller lets go of its address (`src`) when done. */
function loadPicture(file: File): Promise<HTMLImageElement> {
  const picture = new Image();
  return new Promise((resolve, reject) => {
    picture.onload = () => {
      resolve(picture);
    };
    picture.onerror = () => {
      URL.revokeObjectURL(picture.src);
      reject(new Error("not a picture"));
    };
    picture.src = URL.createObjectURL(file);
  });
}

/** Props of {@link PhotoEditor}. */
export interface PhotoEditorProps {
  user: User;
  /** Changes when the photo may have changed, so the browser does not show an old one. */
  photoVersion: number;
}

/** The profile photo, or the first letter of the name, with the ways to choose another photo and to remove it. */
export function PhotoEditor({ user, photoVersion }: PhotoEditorProps) {
  const { t } = useTranslation();
  const toast = useToast();
  const errorText = useErrorText();
  const [chosen, setChosen] = useState<HTMLImageElement | null>(null);
  const remove = useMutation({
    mutationFn: removePhoto,
    onSuccess: () => {
      toast(t("profile.photo.removed"), "success");
    },
    onError: (error) => {
      toast(errorText(error), "error");
    },
  });

  const pick = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = ""; // choosing the same file again must count as a change
    if (!file) return;
    if (!file.type.startsWith("image/")) toast(t("profile.photo.notImage"), "error");
    else
      loadPicture(file)
        .then(setChosen)
        .catch(() => {
          toast(t("profile.photo.unreadable"), "error");
        });
  };
  const close = () => {
    if (chosen) URL.revokeObjectURL(chosen.src);
    setChosen(null);
  };

  const [initial = "?"] = user.display_name.trim() || user.email;
  return (
    <div className="flex flex-col items-center gap-2">
      <div className="relative">
        <span className="flex size-28 items-center justify-center overflow-hidden rounded-full border-4 border-surface bg-brand text-display font-bold text-on-brand">
          {user.has_avatar ? (
            <img
              src={`${API_BASE}/users/me/avatar?t=${String(photoVersion)}`}
              alt={t("profile.photo")}
              className="size-full object-cover"
              data-testid="profile-photo"
            />
          ) : (
            initial.toUpperCase()
          )}
        </span>
        <label
          title={t("profile.photo.change")}
          className="absolute -right-1 -bottom-1 flex size-touch cursor-pointer items-center justify-center rounded-full border-2 border-surface bg-brand text-on-brand hover:bg-brand-strong has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-focus"
        >
          <span className="sr-only">{t("profile.photo.change")}</span>
          <Camera aria-hidden="true" className="size-5" />
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            className="sr-only"
            data-testid="photo-pick"
            onChange={pick}
          />
        </label>
      </div>
      {user.has_avatar ? (
        <Button
          variant="ghost"
          loading={remove.isPending}
          data-testid="photo-remove"
          onClick={() => {
            remove.mutate();
          }}
        >
          {t("profile.photo.remove")}
        </Button>
      ) : null}
      {chosen ? (
        <CropDialog
          photo={chosen}
          onClose={close}
          onSaved={() => {
            close();
            toast(t("profile.photo.saved"), "success");
          }}
        />
      ) : null}
    </div>
  );
}
