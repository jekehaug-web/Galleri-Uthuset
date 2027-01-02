"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { createSeriesAction, deleteSeriesAction, renameSeriesAction } from "@/app/actions/series";

type SeriesRow = {
  id: string;
  name: string;
  artistName: string;
  artworkCount: number;
};

export function SeriesManager({
  series,
  artists,
  isAdmin,
  defaultArtistId,
}: {
  series: SeriesRow[];
  artists: { id: string; name: string }[];
  isAdmin: boolean;
  defaultArtistId: string | null;
}) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  return (
    <div className="flex flex-col gap-5">
      <form
        className="card grid gap-3"
        action={async (formData) => {
          setError(null);
          setMessage(null);
          const result = await createSeriesAction(formData);
          if (result?.error) setError(result.error);
          else {
            setMessage("Serien er opprettet.");
            router.refresh();
          }
        }}
      >
        <h2 className="text-lg font-semibold">Ny serie</h2>
        {isAdmin ? (
          <label className="field">
            <span>Kunstner</span>
            <select name="artistId" defaultValue={defaultArtistId ?? ""} required>
              <option value="" disabled>
                Velg kunstner
              </option>
              {artists.map((artist) => (
                <option key={artist.id} value={artist.id}>
                  {artist.name}
                </option>
              ))}
            </select>
          </label>
        ) : null}
        <label className="field">
          <span>Navn</span>
          <input name="name" required />
        </label>
        <button type="submit" className="btn btn-primary">
          Opprett serie
        </button>
      </form>

      {error ? <p className="error">{error}</p> : null}
      {message ? <p>{message}</p> : null}

      <ul className="flex flex-col gap-3">
        {series.map((item) => (
          <li key={item.id} className="card flex flex-col gap-3">
            <p className="font-medium">
              {item.name}{" "}
              <span className="muted text-sm">
                · {item.artistName} · {item.artworkCount} verk
              </span>
            </p>
            <form
              className="flex flex-col gap-2 sm:flex-row"
              action={async (formData) => {
                setError(null);
                setMessage(null);
                const result = await renameSeriesAction(formData);
                if (result?.error) setError(result.error);
                else {
                  setMessage("Serien har fått nytt navn.");
                  router.refresh();
                }
              }}
            >
              <input type="hidden" name="seriesId" value={item.id} />
              <input name="name" defaultValue={item.name} className="min-h-11 flex-1 rounded-xl border border-[var(--line)] px-3" />
              <button type="submit" className="btn btn-secondary">
                Gi nytt navn
              </button>
            </form>
            <form
              action={async (formData) => {
                setError(null);
                setMessage(null);
                if (!window.confirm(`Slette serien «${item.name}»? Verkene blir stående uten serie.`)) {
                  return;
                }
                formData.set("confirm", "slett");
                const result = await deleteSeriesAction(formData);
                if (result?.error) setError(result.error);
                else {
                  setMessage("Serien er slettet.");
                  router.refresh();
                }
              }}
            >
              <input type="hidden" name="seriesId" value={item.id} />
              <button type="submit" className="btn btn-secondary">
                Slett serie
              </button>
            </form>
          </li>
        ))}
      </ul>
    </div>
  );
}
