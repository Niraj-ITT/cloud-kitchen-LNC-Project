import { describe, expect, it, vi } from "vitest";
import { ApiError, request } from "../api/client.js";
import { canAccess } from "../auth/access.js";
import { formatMoney } from "../utils/money.js";

describe("api client", () => {
  it("adds bearer token header when token is provided", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ status: "ok" }),
    });

    const data = await request("/api/health", { token: "abc-token", fetchImpl: fetchMock });

    expect(data).toEqual({ status: "ok" });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/health",
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: "Bearer abc-token",
        }),
      })
    );
  });

  it("maps error responses to ApiError with code and message", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 400,
      json: async () => ({ error: "INVALID_COUPON", message: "Coupon expired" }),
    });

    await expect(request("/api/orders", { fetchImpl: fetchMock })).rejects.toMatchObject({
      name: "ApiError",
      code: "INVALID_COUPON",
      message: "Coupon expired",
      status: 400,
    });
    expect(new ApiError("CODE", "msg", 400)).toBeInstanceOf(Error);
  });
});

describe("canAccess", () => {
  it("allows matching roles and denies others", () => {
    expect(canAccess("CUSTOMER", ["CUSTOMER"])).toBe(true);
    expect(canAccess("MANAGER", ["OWNER", "MANAGER"])).toBe(true);
    expect(canAccess("CUSTOMER", ["OWNER", "MANAGER"])).toBe(false);
    expect(canAccess(null, ["CUSTOMER"])).toBe(false);
  });
});

describe("formatMoney", () => {
  it("formats string or numeric amounts as INR with 2 decimals", () => {
    expect(formatMoney("420.00")).toBe("₹420.00");
    expect(formatMoney("50")).toBe("₹50.00");
  });
});
