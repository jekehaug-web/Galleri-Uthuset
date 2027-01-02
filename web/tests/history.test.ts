import { describe, expect, it } from "vitest";

import { diffFields, historyChangeLines } from "../src/lib/history";

describe("historikklogging", () => {
  it("logger bare felt som faktisk endret seg, med gammel og ny verdi", () => {
    const changes = diffFields(
      { title: "Fjordlys", price: "4500", status: "tilgjengelig" },
      { title: "Fjordlys", price: "5000", status: "reservert" },
    );
    expect(changes).toEqual({
      price: { from: "4500", to: "5000" },
      status: { from: "tilgjengelig", to: "reservert" },
    });
  });

  it("formaterer tidslinjen med feltnavn", () => {
    const lines = historyChangeLines({
      title: { from: "Gammelt", to: "Nytt" },
      buyer: { from: null, to: "Kari" },
    });
    expect(lines).toEqual(["Tittel: Gammelt → Nytt", "Kjøper: — → Kari"]);
  });

  it("viser status med vanlige etiketter og skjuler interne bildenøkler", () => {
    const lines = historyChangeLines({
      status: { from: "tilgjengelig", to: "solgt" },
      images: { from: "artists/a1/artworks/w1/gammel-original.jpg", to: "nytt bilde, original bevart" },
    });
    expect(lines[0]).toBe("Status: Tilgjengelig → Solgt");
    expect(lines[1]).toBe("Bilder: bildefil → nytt bilde, original bevart");
  });
});
