import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { request } from "../api/client.js";
import { formatMoney } from "../utils/money.js";

export function OrderDetailPage() {
  const { id } = useParams();
  const [order, setOrder] = useState(null);
  const [gatewayToken, setGatewayToken] = useState("ok-token");
  const [payMode, setPayMode] = useState("UPI");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadOrder = useCallback(async () => {
    setError("");
    try {
      const data = await request(`/api/orders/${id}`);
      setOrder(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadOrder();
  }, [loadOrder]);

  async function handlePay() {
    setError("");
    try {
      await request(`/api/orders/${id}/payments`, {
        method: "POST",
        body: { mode: payMode, gateway_token: gatewayToken },
      });
      await loadOrder();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCancel() {
    setError("");
    try {
      const updated = await request(`/api/orders/${id}/cancel`, { method: "POST" });
      setOrder(updated);
    } catch (err) {
      setError(err.message);
    }
  }

  if (loading) return <p>Loading order...</p>;
  if (!order) return <p className="error">{error || "Order not found."}</p>;

  const canPay = order.status === "PLACED" && order.payment_mode !== "COD";
  const canCancel = order.status === "PLACED" || order.status === "CONFIRMED";

  return (
    <div>
      <h2>Order #{order.id}</h2>
      {error && <p className="error">{error}</p>}
      <div className="card">
        <p>
          Status: <span className="badge">{order.status}</span> · Payment:{" "}
          <span className="badge badge-warning">{order.payment_status}</span> ({order.payment_mode})
        </p>
        <p>Order Type: {order.order_type}</p>
        <p>
          Subtotal: {formatMoney(order.subtotal)} | Discount: -{formatMoney(order.discount)} | GST:{" "}
          {formatMoney(order.tax)} | Delivery: {formatMoney(order.delivery_charge)} |{" "}
          <strong>Total: {formatMoney(order.total)}</strong>
        </p>
        <ul>
          {order.items.map((item) => (
            <li key={item.id}>
              {item.quantity}x {item.name} ({formatMoney(item.unit_price)})
            </li>
          ))}
        </ul>
      </div>

      {canPay && (
        <div className="card">
          <h3>Pay Online</h3>
          <div className="row">
            <select value={payMode} onChange={(e) => setPayMode(e.target.value)}>
              <option value="UPI">UPI</option>
              <option value="CARD">Card</option>
            </select>
            <input
              placeholder="Gateway token ('fail' simulates failure)"
              value={gatewayToken}
              onChange={(e) => setGatewayToken(e.target.value)}
            />
            <button type="button" onClick={handlePay}>
              Pay Now
            </button>
          </div>
        </div>
      )}

      {canCancel && (
        <button type="button" className="btn-danger" onClick={handleCancel}>
          Cancel Order
        </button>
      )}
    </div>
  );
}
