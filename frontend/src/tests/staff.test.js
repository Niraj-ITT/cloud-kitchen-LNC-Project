import { describe, expect, it } from "vitest";
import {
  formatRecordRows,
  getNavItemsForRole,
  getNextKitchenStatus,
} from "../utils/staffHelpers.js";

describe("getNavItemsForRole", () => {
  it("shows only kitchen and menu to kitchen staff", () => {
    const labels = getNavItemsForRole("KITCHEN_STAFF").map((item) => item.label);
    expect(labels).toEqual(["Menu", "Kitchen"]);
  });

  it("shows management pages to manager", () => {
    const labels = getNavItemsForRole("MANAGER").map((item) => item.label);
    expect(labels).toEqual(["Menu", "Kitchen", "Manage Orders", "Inventory", "Reports"]);
  });

  it("shows only menu and deliveries to delivery partner", () => {
    const labels = getNavItemsForRole("DELIVERY_PARTNER").map((item) => item.label);
    expect(labels).toEqual(["Menu", "My Deliveries"]);
  });
});

describe("getNextKitchenStatus", () => {
  it("returns next valid kitchen transition or null", () => {
    expect(getNextKitchenStatus("CONFIRMED")).toBe("PREPARING");
    expect(getNextKitchenStatus("PREPARING")).toBe("READY");
    expect(getNextKitchenStatus("READY")).toBeNull();
  });
});

describe("formatRecordRows", () => {
  it("converts report maps into table rows", () => {
    expect(formatRecordRows({ COD: "200.00", UPI: "350.00" })).toEqual([
      { label: "COD", value: "200.00" },
      { label: "UPI", value: "350.00" },
    ]);
  });
});
