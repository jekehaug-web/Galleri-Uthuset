import { mkdir, readFile, unlink, writeFile } from "node:fs/promises";
import path from "node:path";

import { assertSafeStorageKey, type ObjectStorage, type StoredObject } from "./types";

export class LocalDiskStorage implements ObjectStorage {
  readonly driver = "local" as const;

  constructor(private readonly rootDir: string) {}

  private resolve(key: string): string {
    const safe = assertSafeStorageKey(key);
    const full = path.resolve(this.rootDir, safe);
    const root = path.resolve(this.rootDir);
    if (full !== root && !full.startsWith(root + path.sep)) {
      throw new Error("Ugyldig lagringsnøkkel.");
    }
    return full;
  }

  async put(key: string, body: Buffer, contentType: string): Promise<void> {
    void contentType;
    const full = this.resolve(key);
    await mkdir(path.dirname(full), { recursive: true });
    await writeFile(full, body);
  }

  async get(key: string): Promise<StoredObject | null> {
    const full = this.resolve(key);
    try {
      const body = await readFile(full);
      return { key, body, contentType: "application/octet-stream" };
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === "ENOENT") return null;
      throw error;
    }
  }

  async delete(key: string): Promise<void> {
    const full = this.resolve(key);
    try {
      await unlink(full);
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error;
    }
  }
}
