import { describe, expect, it } from "vitest";

import { formatSpecifications, parseSpecifications } from "./vehicle-form";

describe("specification text", () => {
  it("parses Name: value lines and keeps numbers numeric", () => {
    expect(parseSpecifications("Engine: 1.6L\nSeats: 5\n\nbad line\nTorque: 150 Nm\n: x")).toEqual({
      Engine: "1.6L",
      Seats: 5,
      Torque: "150 Nm",
    });
  });

  it("round-trips", () => {
    const specs = { Engine: "1.6L", Seats: 5 };
    expect(parseSpecifications(formatSpecifications(specs))).toEqual(specs);
  });
});
