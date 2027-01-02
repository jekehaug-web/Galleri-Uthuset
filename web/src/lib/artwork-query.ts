import type { ArtworkStatus, ArtworkVisibility, Prisma } from "@prisma/client";

import { STATUS_VALUES, VISIBILITY_VALUES } from "./labels";
import { artistScopeWhere, type SessionActor } from "./tenant";

export type ArtworkListFilters = {
  q?: string;
  status?: string;
  visibility?: string;
  seriesId?: string;
  tag?: string;
};

export function activeArtworkWhere(actor: SessionActor): Prisma.ArtworkWhereInput {
  return {
    deletedAt: null,
    ...artistScopeWhere(actor),
  };
}

export function artworkListWhere(
  actor: SessionActor,
  filters: ArtworkListFilters = {},
): Prisma.ArtworkWhereInput {
  const where: Prisma.ArtworkWhereInput = activeArtworkWhere(actor);
  const q = filters.q?.trim();
  if (q) {
    where.OR = [
      { title: { contains: q, mode: "insensitive" } },
      { description: { contains: q, mode: "insensitive" } },
      { notes: { contains: q, mode: "insensitive" } },
      { buyer: { contains: q, mode: "insensitive" } },
      { technique: { contains: q, mode: "insensitive" } },
      { tags: { some: { tag: { name: { contains: q, mode: "insensitive" } } } } },
    ];
  }
  if (filters.status && STATUS_VALUES.includes(filters.status as ArtworkStatus)) {
    where.status = filters.status as ArtworkStatus;
  }
  if (filters.visibility && VISIBILITY_VALUES.includes(filters.visibility as ArtworkVisibility)) {
    where.visibility = filters.visibility as ArtworkVisibility;
  }
  if (filters.seriesId?.trim()) {
    where.seriesId = filters.seriesId.trim();
  }
  if (filters.tag?.trim()) {
    where.tags = { some: { tag: { name: { equals: filters.tag.trim(), mode: "insensitive" } } } };
  }
  return where;
}
