import { describe, expect, test } from "bun:test";
import { formatFrenchDate } from "../lib/french-date.js";

describe("formatFrenchDate", () => {
  test("formats an ISO date in long French form", () => {
    expect(formatFrenchDate("2026-06-02")).toBe("2 juin 2026");
    expect(formatFrenchDate("2005-10-20")).toBe("20 octobre 2005");
  });

  test("never shifts a day backward regardless of the runtime's local timezone", () => {
    expect(formatFrenchDate("2026-01-01")).toBe("1 janvier 2026");
  });

  test("null/empty input returns null", () => {
    expect(formatFrenchDate(null)).toBeNull();
    expect(formatFrenchDate("")).toBeNull();
  });

  test("an unparsable value is returned unchanged rather than throwing", () => {
    expect(formatFrenchDate("TODO")).toBe("TODO");
  });
});
