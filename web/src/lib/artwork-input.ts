import { z } from "zod";

import { STATUS_VALUES, VISIBILITY_VALUES } from "./labels";

const optionalText = z
  .string()
  .trim()
  .transform((value) => (value.length ? value : null))
  .nullable()
  .optional();

export const artworkFieldsSchema = z.object({
  title: z.string().trim().min(1, "Tittel er påkrevd."),
  description: optionalText,
  price: z
    .union([z.string(), z.number(), z.null()])
    .optional()
    .transform((value) => {
      if (value === null || value === undefined || value === "") return null;
      const num = typeof value === "number" ? value : Number(String(value).replace(",", "."));
      if (!Number.isFinite(num) || num < 0) {
        throw new Error("Pris må være et tall som er 0 eller høyere.");
      }
      return num;
    }),
  currency: z.string().trim().min(1).default("NOK"),
  status: z.enum(STATUS_VALUES as [string, ...string[]]).default("tilgjengelig"),
  visibility: z.enum(VISIBILITY_VALUES as [string, ...string[]]).default("privat"),
  soldAt: z
    .string()
    .trim()
    .optional()
    .nullable()
    .transform((value) => (value ? value : null)),
  buyer: optionalText,
  notes: optionalText,
  dimensions: optionalText,
  technique: optionalText,
  year: z
    .union([z.string(), z.number(), z.null()])
    .optional()
    .transform((value) => {
      if (value === null || value === undefined || value === "") return null;
      const num = typeof value === "number" ? value : Number(value);
      if (!Number.isInteger(num) || num < 0 || num > 3000) {
        throw new Error("År må være et heltall.");
      }
      return num;
    }),
  artistId: z.string().trim().optional().nullable(),
  seriesName: optionalText,
  tags: optionalText,
});

export type ArtworkFields = z.infer<typeof artworkFieldsSchema>;

export function parseTagList(value: string | null | undefined): string[] {
  if (!value) return [];
  const seen = new Set<string>();
  const out: string[] = [];
  for (const part of value.split(/[,;]/)) {
    const tag = part.trim();
    if (!tag) continue;
    const key = tag.toLocaleLowerCase("nb-NO");
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(tag);
  }
  return out;
}

export function requireAtLeastOneImage(count: number): void {
  if (count < 1) {
    throw new Error("Minst ett bilde er påkrevd.");
  }
}
