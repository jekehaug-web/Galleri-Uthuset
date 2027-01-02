import { mkdtemp, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";

import { afterEach, describe, expect, it } from "vitest";

import { createStorage, resolveStorageDriver } from "../src/lib/storage";
import { LocalDiskStorage } from "../src/lib/storage/local";
import { assertSafeStorageKey } from "../src/lib/storage/types";

const tempDirs: string[] = [];

afterEach(async () => {
  await Promise.all(tempDirs.splice(0).map((dir) => rm(dir, { recursive: true, force: true })));
});

describe("storage abstraction", () => {
  it("velger lokal driver som standard", () => {
    expect(resolveStorageDriver(undefined)).toBe("local");
    expect(resolveStorageDriver("azure")).toBe("azure");
  });

  it("lagrer, henter og sletter på lokal disk", async () => {
    const dir = await mkdtemp(path.join(os.tmpdir(), "galleri-storage-"));
    tempDirs.push(dir);
    const storage = new LocalDiskStorage(dir);
    const key = "artists/a1/artworks/w1/bilde-visning.jpg";
    const body = Buffer.from("bilde-bytes");

    await storage.put(key, body, "image/jpeg");
    const loaded = await storage.get(key);
    expect(loaded?.body.equals(body)).toBe(true);

    await storage.delete(key);
    expect(await storage.get(key)).toBeNull();
  });

  it("avviser nøkler som prøver å gå ut av lagerroten", async () => {
    expect(() => assertSafeStorageKey("../hemmelig")).toThrow(/Ugyldig/);
    const dir = await mkdtemp(path.join(os.tmpdir(), "galleri-storage-"));
    tempDirs.push(dir);
    const storage = createStorage({
      STORAGE_DRIVER: "local",
      LOCAL_STORAGE_PATH: dir,
    });
    await expect(storage.put("../utenfor.txt", Buffer.from("x"), "text/plain")).rejects.toThrow();
  });

  it("krever Azure-variabler når driveren er azure", () => {
    expect(() =>
      createStorage({
        STORAGE_DRIVER: "azure",
        AZURE_STORAGE_CONNECTION_STRING: "",
        AZURE_STORAGE_CONTAINER: "",
      }),
    ).toThrow(/AZURE_STORAGE/);
  });
});
