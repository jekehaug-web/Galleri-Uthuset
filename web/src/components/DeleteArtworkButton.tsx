"use client";

import { useState } from "react";

import { deleteArtworkAction } from "@/app/actions/artworks";

export function DeleteArtworkButton({ artworkId, title }: { artworkId: string; title: string }) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) {
    return (
      <button type="button" className="btn btn-secondary" onClick={() => setOpen(true)}>
        Slett verk
      </button>
    );
  }

  return (
    <form
      className="card flex flex-col gap-3"
      action={async (formData) => {
        setError(null);
        formData.set("artworkId", artworkId);
        formData.set("confirm", "slett");
        const result = await deleteArtworkAction(formData);
        if (result?.error) setError(result.error);
      }}
    >
      <p>
        Slette «{title}»? Verket skjules fra listen, men blir liggende i arkivet.
      </p>
      {error ? <p className="error text-sm">{error}</p> : null}
      <div className="flex gap-2">
        <button type="submit" className="btn btn-primary">
          Ja, slett
        </button>
        <button type="button" className="btn btn-secondary" onClick={() => setOpen(false)}>
          Avbryt
        </button>
      </div>
    </form>
  );
}
