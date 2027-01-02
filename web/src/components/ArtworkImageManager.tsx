"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import {
  addArtworkImagesAction,
  removeArtworkImageAction,
  reorderArtworkImagesAction,
  replaceArtworkImageAction,
  setPrimaryArtworkImageAction,
} from "@/app/actions/artworks";

type ImageItem = {
  id: string;
  isPrimary: boolean;
  version: string;
};

export function ArtworkImageManager({
  artworkId,
  images,
}: {
  artworkId: string;
  images: ImageItem[];
}) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const ids = images.map((image) => image.id);

  function finish(result: { error?: string; ok?: boolean } | void) {
    if (result?.error) setError(result.error);
    else router.refresh();
  }

  async function move(imageId: string, direction: -1 | 1) {
    const index = ids.indexOf(imageId);
    const nextIndex = index + direction;
    if (index < 0 || nextIndex < 0 || nextIndex >= ids.length) return;
    const next = [...ids];
    [next[index], next[nextIndex]] = [next[nextIndex], next[index]];
    const formData = new FormData();
    formData.set("artworkId", artworkId);
    formData.set("imageIds", next.join(","));
    finish(await reorderArtworkImagesAction(formData));
  }

  return (
    <section className="card flex flex-col gap-3">
      <h2 className="text-lg font-semibold">Bilder</h2>
      <p className="muted text-sm">Originalen beholdes når du erstatter et bilde. Verket må ha minst ett bilde.</p>
      {error ? <p className="error text-sm">{error}</p> : null}
      <ul className="grid gap-3 sm:grid-cols-2">
        {images.map((image, index) => (
          <li key={image.id} className="overflow-hidden rounded-xl border border-[var(--line)]">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={`/api/bilder/${image.id}?v=${image.version}`} alt="" className="h-40 w-full object-cover" />
            <div className="flex flex-col gap-2 p-3 text-sm">
              <p>{image.isPrimary ? "Hovedbilde" : `Bilde ${index + 1}`}</p>
              <div className="flex flex-wrap gap-2">
                <button type="button" className="btn btn-secondary" onClick={() => move(image.id, -1)}>
                  Opp
                </button>
                <button type="button" className="btn btn-secondary" onClick={() => move(image.id, 1)}>
                  Ned
                </button>
                {!image.isPrimary ? (
                  <form
                    action={async (formData) => {
                      formData.set("artworkId", artworkId);
                      formData.set("imageId", image.id);
                      finish(await setPrimaryArtworkImageAction(formData));
                    }}
                  >
                    <button type="submit" className="btn btn-secondary">
                      Sett som hovedbilde
                    </button>
                  </form>
                ) : null}
                <form
                  action={async (formData) => {
                    formData.set("artworkId", artworkId);
                    formData.set("imageId", image.id);
                    finish(await removeArtworkImageAction(formData));
                  }}
                >
                  <button type="submit" className="btn btn-secondary">
                    Fjern
                  </button>
                </form>
              </div>
              <form
                className="flex flex-col gap-2"
                action={async (formData) => {
                  formData.set("artworkId", artworkId);
                  formData.set("imageId", image.id);
                  finish(await replaceArtworkImageAction(formData));
                }}
              >
                <label className="field">
                  <span>Erstatt bilde</span>
                  <input name="image" type="file" accept="image/*" required />
                </label>
                <button type="submit" className="btn btn-secondary">
                  Erstatt
                </button>
              </form>
            </div>
          </li>
        ))}
      </ul>

      <form
        className="flex flex-col gap-2"
        action={async (formData) => {
          formData.set("artworkId", artworkId);
          finish(await addArtworkImagesAction(formData));
        }}
      >
        <label className="field">
          <span>Ta bilde med kamera</span>
          <input type="file" accept="image/*" capture="environment" name="images" />
        </label>
        <label className="field">
          <span>Legg til flere bilder</span>
          <input type="file" accept="image/*" multiple name="images" />
        </label>
        <button type="submit" className="btn btn-primary">
          Last opp bilder
        </button>
      </form>
    </section>
  );
}
