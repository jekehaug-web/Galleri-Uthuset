export type StoredObject = {
  key: string;
  contentType: string;
  body: Buffer;
};

export interface ObjectStorage {
  readonly driver: "local" | "azure";
  put(key: string, body: Buffer, contentType: string): Promise<void>;
  get(key: string): Promise<StoredObject | null>;
  delete(key: string): Promise<void>;
}

export function assertSafeStorageKey(key: string): string {
  const trimmed = key.trim();
  if (!trimmed) {
    throw new Error("Mangler lagringsnøkkel.");
  }
  if (trimmed.startsWith("/") || trimmed.includes("..") || trimmed.includes("\\")) {
    throw new Error("Ugyldig lagringsnøkkel.");
  }
  return trimmed;
}
