export type SessionActor = {
  id: string;
  role: "admin" | "artist";
  artistId: string | null;
};

export function isAdmin(actor: SessionActor): boolean {
  return actor.role === "admin";
}

/** Prisma-filter: admin ser alt, kunstner bare eget artist_id. */
export function artistScopeWhere(actor: SessionActor): { artistId?: string } {
  if (isAdmin(actor)) return {};
  if (!actor.artistId) {
    return { artistId: "__ingen_tilgang__" };
  }
  return { artistId: actor.artistId };
}

export function canAccessArtist(actor: SessionActor, artistId: string | null | undefined): boolean {
  if (!artistId) return false;
  if (isAdmin(actor)) return true;
  return actor.artistId === artistId;
}

export function resolveWriteArtistId(
  actor: SessionActor,
  requestedArtistId: string | null | undefined,
): string {
  if (isAdmin(actor)) {
    const chosen = (requestedArtistId ?? "").trim();
    if (!chosen) {
      throw new Error("Administrator må velge kunstner.");
    }
    return chosen;
  }
  if (!actor.artistId) {
    throw new Error("Brukeren er ikke knyttet til en kunstner.");
  }
  if (requestedArtistId && requestedArtistId !== actor.artistId) {
    throw new Error("Du kan bare registrere verk for ditt eget arkiv.");
  }
  return actor.artistId;
}
