import { canAccess } from "../auth/access.js";

const NAV_ITEMS = [
  { to: "/", label: "Menu", roles: null },
  { to: "/checkout", label: "Checkout", roles: ["CUSTOMER"] },
  { to: "/orders", label: "My Orders", roles: ["CUSTOMER"] },
  { to: "/kitchen", label: "Kitchen", roles: ["KITCHEN_STAFF", "MANAGER", "OWNER"] },
  { to: "/manage/orders", label: "Manage Orders", roles: ["MANAGER", "OWNER"] },
  { to: "/deliveries", label: "My Deliveries", roles: ["DELIVERY_PARTNER"] },
  { to: "/inventory", label: "Inventory", roles: ["MANAGER", "OWNER"] },
  { to: "/reports", label: "Reports", roles: ["MANAGER", "OWNER"] },
];

export function getNavItemsForRole(role) {
  return NAV_ITEMS.filter((item) => item.roles === null || canAccess(role, item.roles));
}

export function getNextKitchenStatus(status) {
  if (status === "CONFIRMED") return "PREPARING";
  if (status === "PREPARING") return "READY";
  return null;
}

export function formatRecordRows(record) {
  if (!record || typeof record !== "object") {
    return [];
  }
  return Object.entries(record).map(([label, value]) => ({ label, value }));
}
