import { randomUUID } from "node:crypto";

import { afterAll, describe, expect, it } from "vitest";

import { getAccessibleArtwork } from "../src/lib/artwork-access";
import { changeArtworkStatus, softDeleteArtwork } from "../src/lib/artwork-mutations";
import { prisma } from "../src/lib/prisma";
import { todayInOslo } from "../src/lib/sold";
import type { SessionActor } from "../src/lib/tenant";

const suffix = randomUUID().slice(0, 8);

describe("tilgang per artist_id og historikk i databasen", () => {
  const createdArtistIds: string[] = [];

  afterAll(async () => {
    if (createdArtistIds.length) {
      await prisma.artist.deleteMany({ where: { id: { in: createdArtistIds } } });
    }
    await prisma.$disconnect();
  });

  it("lar kunstner bare endre eget verk, logger salg og skjuler mykt slettede verk", async () => {
    const owner = await prisma.artist.create({
      data: { name: `Eier ${suffix}`, email: `eier-${suffix}@example.com` },
    });
    const other = await prisma.artist.create({
      data: { name: `Annen ${suffix}`, email: `annen-${suffix}@example.com` },
    });
    createdArtistIds.push(owner.id, other.id);

    const user = await prisma.user.create({
      data: {
        email: `bruker-${suffix}@example.com`,
        name: "Eier",
        role: "artist",
        artistId: owner.id,
      },
    });

    const artwork = await prisma.artwork.create({
      data: {
        artistId: owner.id,
        title: `Testverk ${suffix}`,
        status: "tilgjengelig",
      },
    });

    const ownerActor: SessionActor = { id: user.id, role: "artist", artistId: owner.id };
    const otherActor: SessionActor = { id: "annen-bruker", role: "artist", artistId: other.id };

    expect(await getAccessibleArtwork(otherActor, artwork.id)).toBeNull();
    await expect(
      changeArtworkStatus(otherActor, artwork.id, { status: "solgt", buyer: "Kari" }),
    ).rejects.toThrow(/ikke tilgang/);

    await changeArtworkStatus(ownerActor, artwork.id, { status: "solgt", buyer: "Kari" });

    const sold = await prisma.artwork.findUnique({ where: { id: artwork.id } });
    expect(sold?.status).toBe("solgt");
    expect(sold?.buyer).toBe("Kari");
    expect(sold?.soldAt?.toISOString().slice(0, 10)).toBe(todayInOslo());

    const history = await prisma.artworkHistory.findMany({
      where: { artworkId: artwork.id, action: "status_endret" },
    });
    expect(history).toHaveLength(1);
    expect(history[0]?.userId).toBe(user.id);
    const changes = history[0]?.changes as {
      status: { from: string; to: string };
      soldAt: { from: null; to: string };
      buyer: { from: null; to: string };
    };
    expect(changes.status).toEqual({ from: "tilgjengelig", to: "solgt" });
    expect(changes.buyer).toEqual({ from: null, to: "Kari" });
    expect(changes.soldAt.to).toBe(todayInOslo());

    await softDeleteArtwork(ownerActor, artwork.id);
    expect(await getAccessibleArtwork(ownerActor, artwork.id)).toBeNull();
    const hidden = await prisma.artwork.findUnique({ where: { id: artwork.id } });
    expect(hidden?.deletedAt).not.toBeNull();
  });
});
