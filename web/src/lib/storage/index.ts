import path from "node:path";

import { AzureBlobStorage } from "./azure";
import { LocalDiskStorage } from "./local";
import type { ObjectStorage } from "./types";

export type { ObjectStorage, StoredObject } from "./types";
export { assertSafeStorageKey } from "./types";
export { LocalDiskStorage } from "./local";
export { AzureBlobStorage } from "./azure";

export function resolveStorageDriver(
  raw: string | null | undefined = process.env.STORAGE_DRIVER,
): "local" | "azure" {
  const value = (raw ?? "local").trim().toLowerCase();
  if (value === "azure") return "azure";
  return "local";
}

export function createStorage(
  env: Record<string, string | undefined> = process.env,
): ObjectStorage {
  const driver = resolveStorageDriver(env.STORAGE_DRIVER);
  if (driver === "azure") {
    return new AzureBlobStorage(
      env.AZURE_STORAGE_CONNECTION_STRING ?? "",
      env.AZURE_STORAGE_CONTAINER ?? "",
    );
  }
  const root = env.LOCAL_STORAGE_PATH?.trim() || path.join(process.cwd(), "data", "uploads");
  return new LocalDiskStorage(root);
}

let cached: ObjectStorage | null = null;

export function getStorage(): ObjectStorage {
  if (!cached) cached = createStorage();
  return cached;
}

export function resetStorageCache(): void {
  cached = null;
}
