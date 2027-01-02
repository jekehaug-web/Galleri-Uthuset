"use client";

import { useMemo, useState } from "react";

import { createArtwork } from "@/app/actions/artworks";
import { TagInput } from "@/components/TagInput";
import { STATUS_LABELS, STATUS_VALUES, VISIBILITY_LABELS, VISIBILITY_VALUES } from "@/lib/labels";

type ArtistOption = { id: string; name: string };

export function ArtworkForm({
  artists,
  defaultArtistId,
  lockArtist,
}: {
  artists: ArtistOption[];
  defaultArtistId: string | null;
  lockArtist: boolean;
}) {
  const [files, setFiles] = useState<File[]>([]);
  const [primaryIndex, setPrimaryIndex] = useState(0);
  const [status, setStatus] = useState("tilgjengelig");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const today = new Date().toISOString().slice(0, 10);

  const previews = useMemo(
    () => files.map((file) => ({ file, url: URL.createObjectURL(file) })),
    [files],
  );

  function onFilesSelected(list: FileList | null) {
    if (!list?.length) return;
    setFiles((current) => [...current, ...Array.from(list)]);
  }

  return (
    <form
      className="flex flex-col gap-4"
      action={async (formData) => {
        setPending(true);
        setError(null);
        formData.delete("images");
        for (const file of files) {
          formData.append("images", file);
        }
        formData.set("primaryIndex", String(primaryIndex));
        const result = await createArtwork(formData);
        if (result?.error) {
          setError(result.error);
          setPending(false);
        }
      }}
    >
      <label className="field">
        <span>Tittel *</span>
        <input name="title" required maxLength={200} />
      </label>

      {!lockArtist ? (
        <label className="field">
          <span>Kunstner *</span>
          <select name="artistId" required defaultValue={defaultArtistId ?? ""}>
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
      ) : (
        <input type="hidden" name="artistId" value={defaultArtistId ?? ""} />
      )}

      <div className="card flex flex-col gap-3">
        <p className="font-medium">Bilder *</p>
        <p className="muted text-sm">Minst ett bilde. Originalen tas vare på, og en visningskopi lages automatisk.</p>
        <label className="field">
          <span>Ta bilde med kamera</span>
          <input
            type="file"
            accept="image/*"
            capture="environment"
            onChange={(event) => {
              onFilesSelected(event.target.files);
              event.target.value = "";
            }}
          />
        </label>
        <label className="field">
          <span>Velg fra filer eller bildebibliotek</span>
          <input
            type="file"
            accept="image/*"
            multiple
            onChange={(event) => {
              onFilesSelected(event.target.files);
              event.target.value = "";
            }}
          />
        </label>
        {previews.length ? (
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {previews.map((preview, index) => (
              <li key={`${preview.file.name}-${index}`} className="overflow-hidden rounded-xl border border-[var(--line)]">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={preview.url} alt="" className="h-32 w-full object-cover" />
                <div className="flex items-center justify-between gap-2 p-2 text-sm">
                  <label className="flex items-center gap-1">
                    <input
                      type="radio"
                      name="primaryChoice"
                      checked={primaryIndex === index}
                      onChange={() => setPrimaryIndex(index)}
                    />
                    Hovedbilde
                  </label>
                  <button
                    type="button"
                    className="muted"
                    onClick={() => {
                      setFiles((current) => current.filter((_, i) => i !== index));
                      setPrimaryIndex((current) => (current === index ? 0 : current > index ? current - 1 : current));
                    }}
                  >
                    Fjern
                  </button>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted text-sm">Ingen bilder valgt ennå.</p>
        )}
      </div>

      <label className="field">
        <span>Beskrivelse</span>
        <textarea name="description" />
      </label>

      <div className="grid gap-3 sm:grid-cols-2">
        <label className="field">
          <span>Pris</span>
          <input name="price" inputMode="decimal" placeholder="F.eks. 4500" />
        </label>
        <label className="field">
          <span>Valuta</span>
          <input name="currency" defaultValue="NOK" />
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
          <select name="visibility" defaultValue="privat">
            {VISIBILITY_VALUES.map((visibility) => (
              <option key={visibility} value={visibility}>
                {VISIBILITY_LABELS[visibility]}
              </option>
            ))}
          </select>
        </label>
        {status === "solgt" ? (
          <>
            <label className="field">
              <span>Dato solgt</span>
              <input name="soldAt" type="date" defaultValue={today} required />
            </label>
            <label className="field">
              <span>Kjøper (valgfritt)</span>
              <input name="buyer" />
            </label>
          </>
        ) : null}
        <label className="field">
          <span>Mål / størrelse</span>
          <input name="dimensions" placeholder="F.eks. 40×50 cm" />
        </label>
        <label className="field">
          <span>Teknikk</span>
          <input name="technique" placeholder="F.eks. olje, akryl" />
        </label>
        <label className="field">
          <span>År</span>
          <input name="year" inputMode="numeric" />
        </label>
        <label className="field">
          <span>Serie</span>
          <input name="seriesName" />
        </label>
      </div>

      <TagInput artistId={defaultArtistId} />
      <label className="field">
        <span>Notater</span>
        <textarea name="notes" />
      </label>

      {error ? <p className="error">{error}</p> : null}

      <button type="submit" className="btn btn-primary" disabled={pending}>
        {pending ? "Lagrer…" : "Lagre verk"}
      </button>
    </form>
  );
}
