import { describe, expect, it } from "vitest";
import { formatVnd, plainVi, railVi } from "@/lib/vi";

describe("plainVi", () => {
  it("writes money the same way as the rest of the app", () => {
    expect(plainVi("Hoàn 1.024.000 VND, phí 8.193đ và 436.000 VNĐ.")).toBe(
      "Hoàn 1.024.000 ₫, phí 8.193 ₫ và 436.000 ₫."
    );
  });
});

describe("plainVi with money written the English way", () => {
  it("uses Vietnamese separators but leaves other numbers alone", () => {
    expect(plainVi("Giữ 898,048 VND của khách, phí 2,08%.")).toBe("Giữ 898.048 ₫ của khách, phí 2,08%.");
  });
});

describe("railVi", () => {
  it("names a marketplace that pays out itself only once", () => {
    expect(railVi("LAZADA", "LAZADA")).toBe("LAZADA");
    expect(railVi("WEB", "BANK_TRANSFER")).toBe("WEB · Chuyển khoản");
  });
});

describe("formatVnd", () => {
  it("never shows a minus sign in front of zero", () => {
    expect(formatVnd(-0)).toBe(formatVnd(0));
    expect(formatVnd(-1000)).toMatch(/^-1\.000/);
  });
});

describe("amounts the AI writes without separators", () => {
  it("groups thousands so an approver can read them", () => {
    expect(plainVi("Hoàn 931000 VND, giữ 1024000đ.")).toBe("Hoàn 931.000 ₫, giữ 1.024.000 ₫.");
  });
  it("leaves record IDs and years alone", () => {
    expect(plainVi("PAY-000369 năm 2026")).toBe("PAY-000369 năm 2026");
  });
});
