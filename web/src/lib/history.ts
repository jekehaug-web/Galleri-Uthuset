export type FieldChange = {
  from: unknown;
  to: unknown;
};

export type HistoryChanges = Record<string, FieldChange>;

export const HISTORY_FIELD_LABELS: Record<string, string> = {
  title: "Tittel",
  description: "Beskrivelse",
  price: "Pris",
  currency: "Valuta",
  status: "Status",
  visibility: "Synlighet",
  soldAt: "Dato solgt",
  buyer: "Kjøper",
  notes: "Notater",
  dimensions: "Mål",
  technique: "Teknikk",
  year: "År",
  series: "Serie",
  tags: "Stikkord",
  images: "Bilder",
  primaryImage: "Hovedbilde",
  imageOrder: "Bilderekkefølge",
  deletedAt: "Slettet",
};

export const HISTORY_ACTION_LABELS: Record<string, string> = {
  opprettet: "Opprettet",
  oppdatert: "Oppdatert",
  status_endret: "Status endret",
  synlighet_endret: "Synlighet endret",
  bilde_lagt_til: "Bilde lagt til",
  bilde_fjernet: "Bilde fjernet",
  bilde_erstattet: "Bilde erstattet",
  bilder_sortert: "Bilder sortert",
  hovedbilde_satt: "Hovedbilde satt",
  slettet: "Slettet",
  serie_endret: "Serie endret",
  tagger_endret: "Stikkord endret",
};

function normalizeValue(value: unknown): unknown {
  if (value === undefined) return null;
  if (value instanceof Date) return value.toISOString().slice(0, 10);
  if (typeof value === "object" && value !== null && "toString" in value && "toFixed" in value) {
    return String(value);
  }
  if (Array.isArray(value)) return value.map((item) => normalizeValue(item));
  return value;
}

function sameValue(a: unknown, b: unknown): boolean {
  return JSON.stringify(normalizeValue(a)) === JSON.stringify(normalizeValue(b));
}

export function diffFields(
  before: Record<string, unknown>,
  after: Record<string, unknown>,
): HistoryChanges {
  const keys = new Set([...Object.keys(before), ...Object.keys(after)]);
  const changes: HistoryChanges = {};
  for (const key of keys) {
    const from = normalizeValue(before[key]);
    const to = normalizeValue(after[key]);
    if (!sameValue(from, to)) {
      changes[key] = { from, to };
    }
  }
  return changes;
}

const STATUS_TEXT: Record<string, string> = {
  tilgjengelig: "Tilgjengelig",
  reservert: "Reservert",
  solgt: "Solgt",
  ikke_til_salgs: "Ikke til salgs",
};

const VISIBILITY_TEXT: Record<string, string> = {
  privat: "Privat",
  offentlig: "Offentlig",
};

function looksLikeStorageKey(value: string): boolean {
  return value.includes("/artworks/") || value.startsWith("artists/");
}

function looksLikeRecordId(value: string): boolean {
  return /^c[a-z0-9]{20,}$/.test(value);
}

export function formatHistoryValue(value: unknown, field?: string): string {
  if (value === null || value === undefined || value === "") return "—";
  if (Array.isArray(value)) {
    if (!value.length) return "—";
    if (value.every((item) => typeof item === "string" && looksLikeRecordId(item))) {
      return `${value.length} bilder`;
    }
    return value.map((item) => formatHistoryValue(item, field)).join(", ");
  }
  if (typeof value === "boolean") return value ? "ja" : "nei";
  if (typeof value === "string") {
    if (field === "status" && STATUS_TEXT[value]) return STATUS_TEXT[value];
    if (field === "visibility" && VISIBILITY_TEXT[value]) return VISIBILITY_TEXT[value];
    if (looksLikeStorageKey(value)) return "bildefil";
    if (looksLikeRecordId(value) && (field === "primaryImage" || field === "images")) return "bilde";
  }
  return String(value);
}

export function historyChangeLines(changes: unknown): string[] {
  if (!changes || typeof changes !== "object" || Array.isArray(changes)) return [];
  const lines: string[] = [];
  for (const [field, raw] of Object.entries(changes as Record<string, unknown>)) {
    const label = HISTORY_FIELD_LABELS[field] ?? field;
    if (raw && typeof raw === "object" && "from" in raw && "to" in raw) {
      const change = raw as FieldChange;
      lines.push(`${label}: ${formatHistoryValue(change.from, field)} → ${formatHistoryValue(change.to, field)}`);
    } else {
      lines.push(`${label}: ${formatHistoryValue(raw, field)}`);
    }
  }
  return lines;
}
