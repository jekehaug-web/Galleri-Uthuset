import { BlobServiceClient } from "@azure/storage-blob";

import { assertSafeStorageKey, type ObjectStorage, type StoredObject } from "./types";

export class AzureBlobStorage implements ObjectStorage {
  readonly driver = "azure" as const;
  private readonly containerName: string;
  private readonly service: BlobServiceClient;

  constructor(connectionString: string, containerName: string) {
    if (!connectionString.trim()) {
      throw new Error("AZURE_STORAGE_CONNECTION_STRING mangler.");
    }
    if (!containerName.trim()) {
      throw new Error("AZURE_STORAGE_CONTAINER mangler.");
    }
    this.containerName = containerName.trim();
    this.service = BlobServiceClient.fromConnectionString(connectionString);
  }

  private async container() {
    const client = this.service.getContainerClient(this.containerName);
    await client.createIfNotExists();
    return client;
  }

  async put(key: string, body: Buffer, contentType: string): Promise<void> {
    const safe = assertSafeStorageKey(key);
    const container = await this.container();
    const blob = container.getBlockBlobClient(safe);
    await blob.uploadData(body, {
      blobHTTPHeaders: { blobContentType: contentType },
    });
  }

  async get(key: string): Promise<StoredObject | null> {
    const safe = assertSafeStorageKey(key);
    const container = await this.container();
    const blob = container.getBlockBlobClient(safe);
    try {
      const download = await blob.downloadToBuffer();
      const props = await blob.getProperties();
      return {
        key: safe,
        body: download,
        contentType: props.contentType || "application/octet-stream",
      };
    } catch (error) {
      const status = (error as { statusCode?: number }).statusCode;
      if (status === 404) return null;
      throw error;
    }
  }

  async delete(key: string): Promise<void> {
    const safe = assertSafeStorageKey(key);
    const container = await this.container();
    await container.getBlockBlobClient(safe).deleteIfExists();
  }
}
