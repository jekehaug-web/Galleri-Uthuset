import Link from "next/link";

import { STATUS_LABELS, STATUS_VALUES, VISIBILITY_LABELS, VISIBILITY_VALUES } from "@/lib/labels";

type SeriesOption = { id: string; name: string; artistName?: string };
type TagOption = { name: string };

export function ArtworkFilters({
  series,
  tags,
  values,
}: {
  series: SeriesOption[];
  tags: TagOption[];
  values: {
    q?: string;
    status?: string;
    visibility?: string;
    seriesId?: string;
    tag?: string;
  };
}) {
  return (
    <form className="card mb-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3" method="get">
      <label className="field sm:col-span-2 lg:col-span-3">
        <span>Søk</span>
        <input name="q" defaultValue={values.q ?? ""} placeholder="Tittel, notat, kjøper eller stikkord" />
      </label>
      <label className="field">
        <span>Status</span>
        <select name="status" defaultValue={values.status ?? ""}>
          <option value="">Alle</option>
          {STATUS_VALUES.map((status) => (
            <option key={status} value={status}>
              {STATUS_LABELS[status]}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        <span>Synlighet</span>
        <select name="visibility" defaultValue={values.visibility ?? ""}>
          <option value="">Alle</option>
          {VISIBILITY_VALUES.map((visibility) => (
            <option key={visibility} value={visibility}>
              {VISIBILITY_LABELS[visibility]}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        <span>Serie</span>
        <select name="seriesId" defaultValue={values.seriesId ?? ""}>
          <option value="">Alle</option>
          {series.map((item) => (
            <option key={item.id} value={item.id}>
              {item.artistName ? `${item.artistName}: ${item.name}` : item.name}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        <span>Stikkord</span>
        <select name="tag" defaultValue={values.tag ?? ""}>
          <option value="">Alle</option>
          {tags.map((tag) => (
            <option key={tag.name} value={tag.name}>
              {tag.name}
            </option>
          ))}
        </select>
      </label>
      <div className="flex items-end gap-2">
        <button type="submit" className="btn btn-primary">
          Filtrer
        </button>
        <Link href="/verk" className="btn btn-secondary">
          Nullstill
        </Link>
      </div>
    </form>
  );
}
