import { describe, expect, it } from "vitest";
import { formatMoney, isBalanced, sumMoney } from "./money";

describe("money", () => {
  it("somma senza errori di virgola mobile", () => {
    expect(sumMoney(["0.10", "0.20"]).toFixed(2)).toBe("0.30");
    expect(sumMoney(["33.33", "33.33", "33.34"]).toFixed(2)).toBe("100.00");
  });

  it("verifica la quadratura esatta", () => {
    expect(isBalanced(["33.33", "33.33", "33.34"], "100.00")).toBe(true);
    expect(isBalanced(["33.33", "33.33", "33.33"], "100.00")).toBe(false);
  });

  it("formatta in italiano senza perdere precisione", () => {
    const normalize = (s: string) => s.replace(/\s/g, " ");
    expect(normalize(formatMoney("12345.5"))).toBe("12.345,50 €");
    // In italiano (CLDR) il separatore delle migliaia compare da 5 cifre in su
    expect(normalize(formatMoney("1234.5"))).toBe("1234,50 €");
    expect(normalize(formatMoney("90071992547409.99"))).toBe("90.071.992.547.409,99 €");
  });
});
