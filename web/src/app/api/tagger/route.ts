import { NextRequest, NextResponse } from "next/server";

import { prisma } from "@/lib/prisma";
import { requireActor } from "@/lib/session";
import { artistScopeWhere, canAccessArtist } from "@/lib/tenant";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const actor = await requireActor();
  const q = request.nextUrl.searchParams.get("q")?.trim() ?? "";
  const requestedArtistId = request.nextUrl.searchParams.get("artistId");
  const artistId =
    actor.role === "admin" ? requestedArtistId || undefined : actor.artistId ?? "__ingen_tilgang__";

  if (actor.role !== "admin" && requestedArtistId && !canAccessArtist(actor, requestedArtistId)) {
    return NextResponse.json({ tags: [] });
  }

  const tags = await prisma.tag.findMany({
    where: {
      ...(artistId ? { artistId } : artistScopeWhere(actor)),
      ...(q ? { name: { contains: q, mode: "insensitive" } } : {}),
    },
    orderBy: { name: "asc" },
    take: 12,
    select: { name: true, artistId: true },
  });

  return NextResponse.json({ tags: tags.map((tag) => tag.name) });
}
