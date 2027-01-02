import sharp from "sharp";
import { describe, expect, it } from "vitest";

import { processArtworkImage } from "../src/lib/images";

describe("image processing", () => {
  it("beholder originalen og lager en visningskopi", async () => {
    const original = await sharp({
      create: { width: 2400, height: 1200, channels: 3, background: "#88aa99" },
    })
      .jpeg()
      .toBuffer();

    const processed = await processArtworkImage(original, "image/jpeg");
    expect(processed.original.equals(original)).toBe(true);
    expect(processed.displayMimeType).toBe("image/jpeg");
    expect(processed.width).toBeLessThanOrEqual(2000);
    expect(processed.height).toBeLessThanOrEqual(2000);
    expect(processed.display.length).toBeGreaterThan(0);
  });
});
