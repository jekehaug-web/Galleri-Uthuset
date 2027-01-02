"use client";

import { useState } from "react";

import { updateArtwork } from "@/app/actions/artworks";
import { TagInput } from "@/components/TagInput";
import { STATUS_LABELS, STATUS_VALUES, VISIBILITY_LABELS, VISIBILITY_VALUES } from "@/lib/labels";

type SeriesOption = { id: string; name: string };

export function ArtworkEditForm({
  artwork,
  series,
}: {
  artwork: {
    id: string;
    artistId: string;
    title: string;
    description: string | null;
    price: string | null;
    currency: string;
    status: string;
    visibility: string;
    soldAt: string | null;
    buyer: string | null;
    notes: string | null;
    dimensions: string | null;
    technique: string | null;
    year: number | null;
    seriesName: string | null;
    tags: string;
  };
  series: SeriesOption[];
}) {
  const [status, setStatus] = useState(artwork.status);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const today = new Date().toISOString().slice(0, 10);

  return (
    <form
      className="flex flex-col gap-4"
      action={async (formData) => {
        setPending(true);
        setError(null);
        formData.set("artworkId", artwork.id);
        const result = await updateArtwork(formData);
        if (result?.error) {
          setError(result.error);
          setPending(false);
        }
      }}
    >
      <label className="field">
        <span>Tittel *</span>
        <input name="title" required defaultValue={artwork.title} />
      </label>
      <label className="field">
        <span>Beskrivelse</span>
        <textarea name="description" defaultValue={artwork.description ?? ""} />
      </label>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="field">
          <span>Pris</span>
          <input name="price" inputMode="decimal" defaultValue={artwork.price ?? ""} />
        </label>
        <label className="field">
          <span>Valuta</span>
          <input name="currency" defaultValue={artwork.currency} />
        </label>
        <label className="field">
          <span>Status</span>
          <select name="status" value={status} onChange={(event) => setStatus(event.target.value)}>
            {STATUS_VALUES.map((value) => (
              <option key={value} value={value}>
                {STATUS_LABELS[value]}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Synlighet</span>
          <select name="visibility" defaultValue={artwork.visibility}>
            {VISIBILITY_VALUES.map((value) => (
              <option key={value} value={value}>
                {VISIBILITY_LABELS[value]}
              </option>
            ))}
          </select>
        </label>
        {status === "solgt" ? (
          <>
            <label className="field">
              <span>Dato solgt</span>
              <input name="soldAt" type="date" defaultValue={artwork.soldAt || today} required />
            </label>
            <label className="field">
              <span>Kjøper (valgfritt)</span>
              <input name="buyer" defaultValue={artwork.buyer ?? ""} />
            </label>
          </>
        ) : (
          <>
            <input type="hidden" name="soldAt" value={artwork.soldAt ?? ""} />
            <input type="hidden" name="buyer" value={artwork.buyer ?? ""} />
          </>
        )}
        <label className="field">
          <span>Mål / størrelse</span>
          <input name="dimensions" defaultValue={artwork.dimensions ?? ""} />
        </label>
        <label className="field">
          <span>Teknikk</span>
          <input name="technique" defaultValue={artwork.technique ?? ""} />
        </label>
        <label className="field">
          <span>År</span>
          <input name="year" inputMode="numeric" defaultValue={artwork.year ?? ""} />
        </label>
        <label className="field">
          <span>Serie</span>
          <input name="seriesName" list="series-options" defaultValue={artwork.seriesName ?? ""} />
          <datalist id="series-options">
            {series.map((item) => (
              <option key={item.id} value={item.name} />
            ))}
          </datalist>
        </label>
      </div>
      <TagInput defaultValue={artwork.tags} artistId={artwork.artistId} />
      <label className="field">
        <span>Notater</span>
        <textarea name="notes" defaultValue={artwork.notes ?? ""} />
      </label>
      {error ? <p className="error">{error}</p> : null}
      <button type="submit" className="btn btn-primary" disabled={pending}>
        {pending ? "Lagrer…" : "Lagre endringer"}
      </button>
    </form>
  );
}
