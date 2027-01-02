import { NextRequest, NextResponse } from "next/server";

import { prisma } from "@/lib/prisma";
import { requireActor } from "@/lib/session";
import { getStorage } from "@/lib/storage";
import { canAccessArtist } from "@/lib/tenant";

export const dynamic = "force-dynamic";

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ id: string }> },
) {
  const actor = await requireActor();
  const { id } = await context.params;
  const image = await prisma.artworkImage.findUnique({
    where: { id },
    include: { artwork: { select: { deletedAt: true } } },
  });
  if (!image || image.artwork.deletedAt || !canAccessArtist(actor, image.artistId)) {
    return new NextResponse("Ikke funnet", { status: 404 });
  }

  const original = request.nextUrl.searchParams.get("original") === "1";
  const key = original ? image.originalStorageKey : image.storageKey;
  const stored = await getStorage().get(key);
  if (!stored) {
    return new NextResponse("Bildet mangler", { status: 404 });
  }

  return new NextResponse(new Uint8Array(stored.body), {
    headers: {
      "Content-Type": original ? stored.contentType || "application/octet-stream" : image.mimeType,
      "Cache-Control": "private, no-cache",
    },
  });
}
