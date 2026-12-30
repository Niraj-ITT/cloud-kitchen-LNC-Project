export function formatMoney(value) {
  const numeric = Number(value ?? 0);
  if (Number.isNaN(numeric)) {
    return "₹0.00";
  }
  return `₹${numeric.toFixed(2)}`;
}
