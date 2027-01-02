-- AlterTable
ALTER TABLE "artworks" ADD COLUMN     "deleted_at" TIMESTAMP(3);

-- CreateIndex
CREATE INDEX "artworks_deleted_at_idx" ON "artworks"("deleted_at");
