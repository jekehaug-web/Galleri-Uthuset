import { ArtworkForm } from "@/components/ArtworkForm";
import { prisma } from "@/lib/prisma";
import { requireActor } from "@/lib/session";

export default async function NewArtworkPage() {
  const actor = await requireActor();
  const artists =
    actor.role === "admin"
      ? await prisma.artist.findMany({ orderBy: { name: "asc" }, select: { id: true, name: true } })
      : [];

  return (
    <main className="mx-auto max-w-2xl">
      <h1 className="text-2xl font-semibold">Nytt verk</h1>
      <p className="muted mt-2 mb-5">Tittel og minst ett bilde er påkrevd. Resten kan fylles inn senere.</p>
      <ArtworkForm
        artists={artists}
        defaultArtistId={actor.artistId}
        lockArtist={actor.role !== "admin"}
      />
    </main>
  );
}
