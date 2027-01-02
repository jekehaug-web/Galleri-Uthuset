import type { ArtworkStatus } from "@prisma/client";

export function todayInOslo(now: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Oslo" }).format(now);
}

export function parseDateOnly(value: string | null | undefined): Date | null {
  const text = (value ?? "").trim();
  if (!text) return null;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) {
    throw new Error("Ugyldig salgsdato.");
  }
  const date = new Date(`${text}T12:00:00.000Z`);
  if (Number.isNaN(date.getTime())) {
    throw new Error("Ugyldig salgsdato.");
  }
  return date;
}

export function dateOnlyString(value: Date | null | undefined): string | null {
  if (!value) return null;
  return value.toISOString().slice(0, 10);
}

export function resolveSoldFields(input: {
  nextStatus: ArtworkStatus;
  soldAt?: string | null;
  buyer?: string | null;
  previousSoldAt?: Date | null;
  previousBuyer?: string | null;
  today?: string;
}): { soldAt: Date | null; buyer: string | null } {
  const buyerText = input.buyer === undefined ? input.previousBuyer ?? null : input.buyer?.trim() || null;

  if (input.nextStatus !== "solgt") {
    return {
      soldAt: input.previousSoldAt ?? null,
      buyer: buyerText,
    };
  }

  const soldAtText = (input.soldAt ?? "").trim() || dateOnlyString(input.previousSoldAt) || input.today || todayInOslo();
  return {
    soldAt: parseDateOnly(soldAtText),
    buyer: buyerText,
  };
}
