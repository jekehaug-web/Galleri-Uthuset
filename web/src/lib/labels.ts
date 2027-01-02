import type { ArtworkStatus, ArtworkVisibility, Role } from "@prisma/client";

export const STATUS_LABELS: Record<ArtworkStatus, string> = {
  tilgjengelig: "Tilgjengelig",
  reservert: "Reservert",
  solgt: "Solgt",
  ikke_til_salgs: "Ikke til salgs",
};

export const VISIBILITY_LABELS: Record<ArtworkVisibility, string> = {
  privat: "Privat",
  offentlig: "Offentlig",
};

export const ROLE_LABELS: Record<Role, string> = {
  admin: "Administrator",
  artist: "Kunstner",
};

export const STATUS_VALUES = Object.keys(STATUS_LABELS) as ArtworkStatus[];
export const VISIBILITY_VALUES = Object.keys(VISIBILITY_LABELS) as ArtworkVisibility[];
