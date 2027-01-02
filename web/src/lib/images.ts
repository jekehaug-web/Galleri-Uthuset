import { randomUUID } from "node:crypto";

import sharp from "sharp";

const DISPLAY_MAX_EDGE = 2000;
const DISPLAY_JPEG_QUALITY = 82;

export type ProcessedImage = {
  original: Buffer;
  originalMimeType: string;
  display: Buffer;
  displayMimeType: "image/jpeg";
  width: number;
  height: number;
};

const ALLOWED_MIME = new Set([
  "image/jpeg",
  "image/jpg",
  "image/png",
  "image/webp",
  "image/heic",
  "image/heif",
  "image/gif",
]);

export function isAllowedImageMime(mime: string | null | undefined): boolean {
  if (!mime) return false;
  return ALLOWED_MIME.has(mime.toLowerCase());
}

export async function processArtworkImage(
  input: Buffer,
  mimeType: string | null | undefined,
): Promise<ProcessedImage> {
  if (!input.length) {
    throw new Error("Tom bildedata.");
  }

  const image = sharp(input, { failOn: "none" }).rotate();
  const meta = await image.metadata();
  if (!meta.width || !meta.height) {
    throw new Error("Kunne ikke lese bildedimensjoner.");
  }

  const display = await image
    .clone()
    .resize({
      width: DISPLAY_MAX_EDGE,
      height: DISPLAY_MAX_EDGE,
      fit: "inside",
      withoutEnlargement: true,
    })
    .jpeg({ quality: DISPLAY_JPEG_QUALITY, mozjpeg: true })
    .toBuffer({ resolveWithObject: true });

  return {
    original: input,
    originalMimeType: mimeType && isAllowedImageMime(mimeType) ? mimeType : "application/octet-stream",
    display: display.data,
    displayMimeType: "image/jpeg",
    width: display.info.width,
    height: display.info.height,
  };
}

export function buildImageKeys(options: {
  artistId: string;
  artworkId: string;
  originalExtension: string;
}): { displayKey: string; originalKey: string } {
  const id = randomUUID();
  const ext = options.originalExtension.replace(/^\./, "").toLowerCase() || "bin";
  const base = `artists/${options.artistId}/artworks/${options.artworkId}/${id}`;
  return {
    displayKey: `${base}-visning.jpg`,
    originalKey: `${base}-original.${ext}`,
  };
}

export function extensionFromMime(mime: string | null | undefined, filename?: string | null): string {
  const lower = (mime ?? "").toLowerCase();
  if (lower.includes("png")) return "png";
  if (lower.includes("webp")) return "webp";
  if (lower.includes("gif")) return "gif";
  if (lower.includes("heic") || lower.includes("heif")) return "heic";
  if (lower.includes("jpeg") || lower.includes("jpg")) return "jpg";
  const fromName = filename?.split(".").pop()?.toLowerCase();
  if (fromName && /^[a-z0-9]{2,5}$/.test(fromName)) return fromName;
  return "jpg";
}
