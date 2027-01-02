import { describe, expect, it } from "vitest";

import { resolveSoldFields, todayInOslo } from "../src/lib/sold";

describe("statusendring til solgt", () => {
  it("setter dagens dato når salgsdato ikke er oppgitt, og kjøper er valgfri", () => {
    const today = todayInOslo(new Date("2027-01-02T12:00:00Z"));
    const result = resolveSoldFields({
      nextStatus: "solgt",
      soldAt: "",
      buyer: "  Kari  ",
      today,
    });
    expect(result.buyer).toBe("Kari");
    expect(result.soldAt?.toISOString().slice(0, 10)).toBe(today);
  });

  it("bruker oppgitt dato og tillater tom kjøper", () => {
    const result = resolveSoldFields({
      nextStatus: "solgt",
      soldAt: "2026-12-24",
      buyer: "",
      today: "2027-01-02",
    });
    expect(result.soldAt?.toISOString().slice(0, 10)).toBe("2026-12-24");
    expect(result.buyer).toBeNull();
  });

  it("avviser ugyldig salgsdato", () => {
    expect(() =>
      resolveSoldFields({
        nextStatus: "solgt",
        soldAt: "02.01.2027",
        buyer: null,
      }),
    ).toThrow(/Ugyldig salgsdato/);
  });
});
