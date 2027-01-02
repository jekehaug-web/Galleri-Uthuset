import { NextResponse } from "next/server";

import { prisma } from "@/lib/prisma";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    await prisma.$queryRaw`SELECT 1`;
    return NextResponse.json({
      status: "ok",
      database: "ok",
      tid: new Date().toISOString(),
    });
  } catch {
    return NextResponse.json(
      {
        status: "feil",
        database: "utilgjengelig",
        tid: new Date().toISOString(),
      },
      { status: 503 },
    );
  }
}
