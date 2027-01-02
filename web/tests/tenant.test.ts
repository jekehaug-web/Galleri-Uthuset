import { describe, expect, it } from "vitest";

import {
  artistScopeWhere,
  canAccessArtist,
  resolveWriteArtistId,
  type SessionActor,
} from "../src/lib/tenant";

const admin: SessionActor = { id: "u-admin", role: "admin", artistId: "a1" };
const artist: SessionActor = { id: "u-artist", role: "artist", artistId: "a1" };
const other: SessionActor = { id: "u-other", role: "artist", artistId: "a2" };

describe("tenant scoping", () => {
  it("lar administrator se alle artist_id", () => {
    expect(artistScopeWhere(admin)).toEqual({});
    expect(canAccessArtist(admin, "a2")).toBe(true);
  });

  it("begrenser kunstner til eget artist_id", () => {
    expect(artistScopeWhere(artist)).toEqual({ artistId: "a1" });
    expect(canAccessArtist(artist, "a1")).toBe(true);
    expect(canAccessArtist(artist, "a2")).toBe(false);
    expect(canAccessArtist(other, "a1")).toBe(false);
  });

  it("hindrer kunstner i å skrive til et annet arkiv", () => {
    expect(resolveWriteArtistId(artist, "a1")).toBe("a1");
    expect(() => resolveWriteArtistId(artist, "a2")).toThrow(/eget arkiv/);
    expect(resolveWriteArtistId(admin, "a2")).toBe("a2");
    expect(() => resolveWriteArtistId(admin, "")).toThrow(/velge kunstner/);
  });
});
