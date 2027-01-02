"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { updateArtworkStatusAction, updateArtworkVisibilityAction } from "@/app/actions/artworks";
import { STATUS_LABELS, STATUS_VALUES, VISIBILITY_LABELS, VISIBILITY_VALUES } from "@/lib/labels";

export function ArtworkQuickActions({
  artworkId,
  status,
  visibility,
  soldAt,
  buyer,
}: {
  artworkId: string;
  status: string;
  visibility: string;
  soldAt: string | null;
  buyer: string | null;
}) {
  const router = useRouter();
  const [pendingStatus, setPendingStatus] = useState(status);
  const [askSold, setAskSold] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const today = new Date().toISOString().slice(0, 10);

  return (
    <div className="flex flex-col gap-2">
      <div className="grid gap-2 sm:grid-cols-2">
        <label className="field">
          <span>Status</span>
          <select
            value={pendingStatus}
            onChange={async (event) => {
              const next = event.target.value;
              setPendingStatus(next);
              setError(null);
              if (next === "solgt") {
                setAskSold(true);
                return;
              }
              const formData = new FormData();
              formData.set("artworkId", artworkId);
              formData.set("status", next);
              const result = await updateArtworkStatusAction(formData);
              if (result?.error) setError(result.error);
              else router.refresh();
            }}
          >
            {STATUS_VALUES.map((value) => (
              <option key={value} value={value}>
                {STATUS_LABELS[value]}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Synlighet</span>
          <select
            defaultValue={visibility}
            onChange={async (event) => {
              setError(null);
              const formData = new FormData();
              formData.set("artworkId", artworkId);
              formData.set("visibility", event.target.value);
              const result = await updateArtworkVisibilityAction(formData);
              if (result?.error) setError(result.error);
              else router.refresh();
            }}
          >
            {VISIBILITY_VALUES.map((value) => (
              <option key={value} value={value}>
                {VISIBILITY_LABELS[value]}
              </option>
            ))}
          </select>
        </label>
      </div>

      {askSold ? (
        <form
          className="card grid gap-2"
          action={async (formData) => {
            setError(null);
            formData.set("artworkId", artworkId);
            formData.set("status", "solgt");
            const result = await updateArtworkStatusAction(formData);
            if (result?.error) {
              setError(result.error);
              return;
            }
            setAskSold(false);
            router.refresh();
          }}
        >
          <p className="font-medium">Merk som solgt</p>
          <label className="field">
            <span>Dato solgt</span>
            <input name="soldAt" type="date" defaultValue={soldAt || today} required />
          </label>
          <label className="field">
            <span>Kjøper (valgfritt)</span>
            <input name="buyer" defaultValue={buyer ?? ""} />
          </label>
          <div className="flex gap-2">
            <button type="submit" className="btn btn-primary">
              Lagre salg
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                setAskSold(false);
                setPendingStatus(status);
              }}
            >
              Avbryt
            </button>
          </div>
        </form>
      ) : null}
      {error ? <p className="error text-sm">{error}</p> : null}
    </div>
  );
}
