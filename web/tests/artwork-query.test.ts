import { describe, expect, it } from "vitest";

import { activeArtworkWhere, artworkListWhere } from "../src/lib/artwork-query";
import type { SessionActor } from "../src/lib/tenant";

const artist: SessionActor = { id: "u1", role: "artist", artistId: "a1" };
const admin: SessionActor = { id: "u2", role: "admin", artistId: null };

describe("verkfilter og tilgang", () => {
  it("skjuler slettede verk og begrenser kunstner til eget artist_id", () => {
    expect(activeArtworkWhere(artist)).toEqual({ deletedAt: null, artistId: "a1" });
    expect(activeArtworkWhere(admin)).toEqual({ deletedAt: null });
  });

  it("kombinerer søk, status, synlighet, serie og tagg", () => {
    const where = artworkListWhere(artist, {
      q: "fjord",
      status: "solgt",
      visibility: "privat",
      seriesId: "s1",
      tag: "kyst",
    });
    expect(where.artistId).toBe("a1");
    expect(where.deletedAt).toBeNull();
    expect(where.status).toBe("solgt");
    expect(where.visibility).toBe("privat");
    expect(where.seriesId).toBe("s1");
    expect(where.OR).toHaveLength(6);
  });
});
