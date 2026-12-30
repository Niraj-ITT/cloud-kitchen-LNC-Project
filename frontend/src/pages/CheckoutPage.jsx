import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { request } from "../api/client.js";
import { formatMoney } from "../utils/money.js";

export function CheckoutPage({ cart, onUpdateQty, onClearCart }) {
  const navigate = useNavigate();
  const [orderType, setOrderType] = useState("DELIVERY");
  const [paymentMode, setPaymentMode] = useState("UPI");
  const [couponCode, setCouponCode] = useState("");
  const [addresses, setAddresses] = useState([]);
  const [zones, setZones] = useState([]);
  const [addressId, setAddressId] = useState("");
  const [newAddress, setNewAddress] = useState("");
  const [newZoneId, setNewZoneId] = useState("");
  const [bill, setBill] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([request("/api/addresses"), request("/api/zones", { token: null })])
      .then(([addrData, zoneData]) => {
        setAddresses(addrData);
        setZones(zoneData);
        if (addrData.length > 0) setAddressId(String(addrData[0].id));
        if (zoneData.length > 0) setNewZoneId(String(zoneData[0].id));
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  async function handleAddAddress(event) {
    event.preventDefault();
    setError("");
    try {
      const created = await request("/api/addresses", {
        method: "POST",
        body: { address_text: newAddress, zone: Number(newZoneId) },
      });
      setAddresses([...addresses, created]);
      setAddressId(String(created.id));
      setNewAddress("");
    } catch (err) {
      setError(err.message);
    }
  }

  function buildOrderPayload() {
    return {
      order_type: orderType,
      items: cart.map((c) => ({ menu_item_id: c.id, quantity: c.quantity })),
      address_id: orderType === "DELIVERY" && addressId ? Number(addressId) : null,
      coupon_code: couponCode.trim() || null,
    };
  }

  async function handlePreview() {
    setError("");
    try {
      const data = await request("/api/orders/preview", {
        method: "POST",
        body: buildOrderPayload(),
      });
      setBill(data);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handlePlaceOrder() {
    setError("");
    try {
      const order = await request("/api/orders", {
        method: "POST",
        body: { ...buildOrderPayload(), payment_mode: paymentMode },
      });
      onClearCart();
      navigate(`/orders/${order.id}`);
    } catch (err) {
      setError(err.message);
    }
  }

  if (loading) return <p>Loading checkout...</p>;
  if (cart.length === 0) return <p>Your cart is empty. Add items from the menu first.</p>;

  return (
    <div>
      <h2>Checkout</h2>
      {error && <p className="error">{error}</p>}
      <div className="card">
        <h3>Cart Items</h3>
        <table>
          <thead>
            <tr>
              <th>Item</th>
              <th>Price</th>
              <th>Qty</th>
            </tr>
          </thead>
          <tbody>
            {cart.map((item) => (
              <tr key={item.id}>
                <td>{item.name}</td>
                <td>{formatMoney(item.price)}</td>
                <td>
                  <input
                    type="number"
                    min="0"
                    style={{ width: "70px" }}
                    value={item.quantity}
                    onChange={(e) => onUpdateQty(item.id, Number(e.target.value))}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <div className="form-group">
          <label>Order Type</label>
          <select value={orderType} onChange={(e) => setOrderType(e.target.value)}>
            <option value="DELIVERY">Delivery</option>
            <option value="PICKUP">Pickup</option>
          </select>
        </div>

        {orderType === "DELIVERY" && (
          <>
            <div className="form-group">
              <label>Delivery Address</label>
              <select value={addressId} onChange={(e) => setAddressId(e.target.value)}>
                <option value="">Select address</option>
                {addresses.map((addr) => (
                  <option key={addr.id} value={addr.id}>
                    {addr.address_text} ({addr.zone_name} - {formatMoney(addr.delivery_charge)})
                  </option>
                ))}
              </select>
            </div>
            <form onSubmit={handleAddAddress} className="row">
              <input
                placeholder="New address"
                value={newAddress}
                onChange={(e) => setNewAddress(e.target.value)}
                required
              />
              <select value={newZoneId} onChange={(e) => setNewZoneId(e.target.value)}>
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.name} ({formatMoney(z.delivery_charge)})
                  </option>
                ))}
              </select>
              <button type="submit" className="btn-secondary">
                Add Address
              </button>
            </form>
          </>
        )}

        <div className="form-group" style={{ marginTop: "0.75rem" }}>
          <label>Coupon Code</label>
          <input value={couponCode} onChange={(e) => setCouponCode(e.target.value)} />
        </div>
        <div className="form-group">
          <label>Payment Mode</label>
          <select value={paymentMode} onChange={(e) => setPaymentMode(e.target.value)}>
            <option value="UPI">UPI</option>
            <option value="CARD">Card</option>
            <option value="COD">Cash on Delivery</option>
          </select>
        </div>
        <div className="row">
          <button type="button" className="btn-secondary" onClick={handlePreview}>
            Preview Bill
          </button>
          <button type="button" onClick={handlePlaceOrder}>
            Place Order
          </button>
        </div>
      </div>

      {bill && (
        <div className="card">
          <h3>Bill Preview</h3>
          {bill.coupon_error && <p className="error">{bill.coupon_error}</p>}
          <p>Subtotal: {formatMoney(bill.subtotal)}</p>
          <p>Discount: -{formatMoney(bill.discount)}</p>
          <p>Taxable Amount: {formatMoney(bill.taxable_amount)}</p>
          <p>GST: {formatMoney(bill.tax)}</p>
          <p>Delivery Charge: {formatMoney(bill.delivery_charge)}</p>
          <p>
            <strong>Total: {formatMoney(bill.total)}</strong>
          </p>
        </div>
      )}
    </div>
  );
}
